"""PEANUTS: bounded Scimitar v27 Forge reader with optional strict native LZO1X."""
import struct
import contextlib
import mmap
import tempfile
import os

MAGIC = b'scimitar\0'
BLOCK = bytes.fromhex('33aafb5799fa0410')
MAX_BLOCK = 128 << 20  # Intro's largest decoded block is 93,359,156 bytes.
SPOOL = 8 << 20  # Small blocks need no filesystem access; large ones stay disk-backed.


try:
    import _nxlzo  # pyright: ignore[reportMissingImports] # PEANUTS: optional extension, built from nxlzo.c for the APK and tests
except ImportError:
    _nxlzo = None


def lzo1x(src, size):
    if _nxlzo is not None:
        return _nxlzo.decode(src, size)
    return lzo1x_python(src, size)


def lzo1x_python(src, size):
    if not 0 <= size <= MAX_BLOCK:
        raise ValueError('invalid LZO output size')
    p = 0
    out = bytearray()

    def byte():
        nonlocal p
        if p >= len(src): raise ValueError('truncated LZO token')
        v = src[p]; p += 1
        return v

    def extended(base):
        n = byte()
        while n == 0:
            base += 255
            if base > size: raise ValueError('oversized LZO length')
            n = byte()
        return base + n

    def literals(n):
        nonlocal p
        if n > len(src) - p or n > size - len(out): raise ValueError('LZO literal overflow')
        out.extend(src[p:p+n]); p += n

    def match(distance, n):
        if not 0 < distance <= len(out) or n > size - len(out): raise ValueError('LZO match overflow')
        start = len(out) - distance
        if n <= distance: out.extend(out[start:start+n])
        else:
            pattern = out[start:]
            out.extend((pattern * ((n + distance - 1)//distance))[:n])

    state = 0
    t = byte()
    if t > 17:
        n = t - 17; literals(n); state = min(n, 4); t = byte()
    while True:
        if t < 16 and state == 0:
            n = t if t else extended(15)
            literals(n + 3); state = 4; t = byte(); continue
        if t >= 64:
            n = (t >> 5) + 1; distance = 1 + ((t >> 2) & 7) + (byte() << 3); tail = t & 3
        elif t >= 32:
            n = (t & 31) or extended(31)
            w = byte() | (byte() << 8); distance = 1 + (w >> 2); tail = w & 3; n += 2
        elif t >= 16:
            n = (t & 7) or extended(7)
            w = byte() | (byte() << 8); distance = ((t & 8) << 11) + (w >> 2); tail = w & 3
            if distance == 0:
                if t != 17 or w != 0 or p != len(src) or len(out) != size: raise ValueError('invalid LZO end marker or size')
                return bytes(out)
            distance += 0x4000; n += 2
        else:
            n = 3 if state == 4 else 2
            distance = (0x801 if state == 4 else 1) + (t >> 2) + (byte() << 2); tail = t & 3
        match(distance, n); literals(tail); state = tail; t = byte()


def entries(d):
    if len(d) < 21 or d[:9] != MAGIC or struct.unpack_from('<I', d, 9)[0] != 27:
        raise ValueError('not a Scimitar v27 Forge')
    hdr = struct.unpack_from('<Q', d, 13)[0]
    if not 21 <= hdr <= len(d) - 44: raise ValueError('Forge data header outside file')
    count = struct.unpack_from('<I', d, hdr)[0]
    if count > len(d) // 212: raise ValueError('Forge entry count exceeds file capacity')
    tab = struct.unpack_from('<q', d, hdr + 36)[0]
    seen = set(); out = []
    while tab != -1:
        if tab in seen or not 0 <= tab <= len(d)-48: raise ValueError('invalid Forge table chain')
        seen.add(tab)
        n, _, idx, nxt, _, _, names, _ = struct.unpack_from('<IIqqIIqq', d, tab)
        if n > count-len(out) or not 0 <= idx <= len(d)-20*n or not 0 <= names <= len(d)-192*n:
            raise ValueError('Forge index outside file')
        for i in range(n):
            off, _, size = struct.unpack_from('<QQI', d, idx + 20*i)
            if off > len(d) or size > len(d)-off: raise ValueError('Forge entry outside file')
            name = bytes(d[names+192*i+44:names+192*(i+1)]).split(b'\0',1)[0].decode('latin1')
            out.append((off,size,name))
        tab = nxt
    if len(out) != count: raise ValueError('Forge entry count mismatch')
    ranges = sorted((off, off + size) for off, size, _ in out if size)
    if any(b > c for (_, b), (c, _) in zip(ranges, ranges[1:])):
        raise ValueError('overlapping Forge entries')
    return out


def block_layouts(d, off, size):
    """Validate the length-prefixed dependencies, then walk contiguous blocks.

    Dependency payloads have several schemas; their declared byte extent is the
    authority. Never search through them (or damaged data) for compression magic.
    GlobalMetaFile is archive metadata, not a compressed entry; callers skip it.
    """
    if not 0 <= off <= len(d) or not 0 <= size <= len(d)-off:
        raise ValueError('Forge entry outside file')
    # DLC indexes can contain zero-length entries with opaque names.
    # Bounds still apply, and nonempty entries require their full header.
    if size == 0: return
    end = off + size
    if size < 8: raise ValueError('truncated Forge dependency header')
    dep = struct.unpack_from('<I', d, off)[0]
    if dep < 4 or dep > size - 4: raise ValueError('Forge dependencies outside entry')
    p = off + 4 + dep
    if p == end: raise ValueError('Forge entry has no compression blocks')
    while p < end:
        if p + 17 > end or d[p:p+8] != BLOCK:
            raise ValueError('invalid or truncated Forge block header')
        ver, typ, _, _, n = struct.unpack_from('<HBHHH', d, p+8)
        if typ != 0 or ver not in (1, 2): raise ValueError('unsupported Forge compression')
        if not n: raise ValueError('empty Forge chunk table')
        fmt = '<HH' if ver == 1 else '<II'; stride = struct.calcsize(fmt)
        q = p + 17 + stride*n
        if q > end: raise ValueError('truncated Forge chunk table')
        chunks = []
        for i in range(n):
            raw, stored = struct.unpack_from(fmt, d, p+17+stride*i)
            # Keep the existing decode allocation bound per chunk; large blocks
            # are streamed to disk instead of growing a whole-block allocation.
            if not 0 < raw <= MAX_BLOCK or not stored or stored > MAX_BLOCK or q+4+stored > end:
                raise ValueError('Forge chunk outside bounds')
            if raw > 256 * stored: raise ValueError('impossible LZO expansion ratio')
            chunks.append((raw, stored, q+4)); q += 4+stored
        yield p-off, chunks
        p = q


def decoded_chunks(d, chunks):
    for raw, stored, at in chunks:
        if _nxlzo is not None and raw != stored:
            # PEANUTS: export the mapped NUP extent directly; release before its mapping closes.
            with memoryview(d) as source, source[at:at+stored] as c:
                decoded = lzo1x(c, raw)
        else:
            c = d[at:at+stored]
            decoded = c if raw == stored else lzo1x(c, raw)
        if len(decoded) != raw: raise ValueError('Forge decoded chunk size mismatch')
        yield decoded


@contextlib.contextmanager
def decoded_view(d, chunks, directory=None):
    """Bounded RAM for small blocks; a disk-backed mapping for large ones.

    Keep a named temporary file until the mapping closes: Android shared
    storage may not support anonymous/unlinked files or path-based statvfs.
    The app supplies its private cache directory. Writes report ENOSPC directly.
    """
    total = sum(raw for raw, _, _ in chunks)
    if total <= SPOOL:
        yield b''.join(decoded_chunks(d, chunks))
        return
    directory = directory or os.environ.get('DM_FORGE_TEMP') or os.environ.get('TMPDIR') or None
    try:
        stream = tempfile.NamedTemporaryFile(prefix=f'forge-{os.getpid()}-block-', dir=directory)  # PEANUTS: reclaim dead workers' spools
    except OSError as e:
        raise OSError(f'Forge spool create in {directory!r}: {e}') from e
    with stream:
        try:
            for decoded in decoded_chunks(d, chunks):
                stream.write(decoded)
            stream.flush()
            view = mmap.mmap(stream.fileno(), total, access=mmap.ACCESS_READ)
        except OSError as e:
            raise OSError(f'Forge spool write/map ({total} bytes, {stream.name}): {e}') from e
        with view:
            yield view


def decoded_blocks(d, off, size):
    """Compatibility bytes iterator for small callers; the scanner uses views."""
    for pos, chunks in block_layouts(d, off, size):
        if sum(raw for raw, _, _ in chunks) > MAX_BLOCK:
            raise ValueError('Forge block requires incremental decoded_view')
        with decoded_view(d, chunks) as view:
            yield pos, view[:]


# PEANUTS: one run owns decoded NUP sources; workers open immutable named files. A source
# with codec 0 stays mapped in place, even when it is over a gigabyte.
SOURCES = None


@contextlib.contextmanager
def source_cache():
    global SOURCES
    previous = SOURCES
    # The app owns DM_FORGE_TEMP. Reclaim only files whose creating process is
    # gone; a second live Prepare/worker is never disturbed.
    directory = os.environ.get('DM_FORGE_TEMP')
    if directory and os.path.isdir(directory):
        for name in os.listdir(directory):
            parts = name.split('-', 3)
            if len(parts) != 4 or parts[0] != 'forge' or not parts[1].isdigit() or parts[2] not in ('block', 'source'): continue
            try: os.kill(int(parts[1]), 0)
            except ProcessLookupError:
                try: os.unlink(os.path.join(directory, name))
                except FileNotFoundError: pass
            except PermissionError: pass
    with contextlib.ExitStack() as stack:
        SOURCES = ({}, stack)
        try:
            yield
        finally:
            SOURCES = previous


def source_path(path):
    """Decode a compressed NUP file once, never once per range/worker.

    Names are private and live until the pool closes. Nothing survives a Prepare
    retry as an authority: NUP identity, hash and length are checked again.
    """
    import hashlib
    import nup
    resolved = nup.resolve(path)
    if resolved is None or resolved[0].record(resolved[1])[4] == nup.RAW:
        return path
    if SOURCES is None:
        return None  # A library caller without an owning scope scans it whole.
    sources, stack = SOURCES
    node, key = resolved
    size, _, _, sha, _ = node.record(key)
    identity = (node.path, key, sha)
    if identity not in sources:
        directory = os.environ.get('DM_FORGE_TEMP') or os.environ.get('TMPDIR') or None
        dest = stack.enter_context(tempfile.NamedTemporaryFile(prefix=f'forge-{os.getpid()}-source-', dir=directory))
        digest, got = hashlib.sha256(), 0
        with node.open(key) as src:
            while data := src.read(8 << 20):
                dest.write(data); digest.update(data); got += len(data)
        dest.flush()
        if got != size or (not getattr(node, 'synthetic', False) and digest.digest() != sha):
            raise ValueError('Forge NUP source size or SHA-256 mismatch')
        sources[identity] = dest.name
        print(f'forge source: {size} bytes decoded once from NUP', flush=True)
    return sources[identity]


def ranges(d, budget=16 << 20):
    """Ordered work units at complete block boundaries, weighted by decoded bytes.

    Parsing every entry and chunk table precedes scheduling. A corrupt archive
    never turns into a successful partial plan. Blocks stay whole: shader data
    and variation pairs may span compressed chunks inside one block.
    """
    batch, weight = [], 0
    for i, (off, size, name) in enumerate(entries(d)):
        if name == 'GlobalMetaFile': continue
        for pos, chunks in block_layouts(d, off, size):
            raw = sum(n for n, _, _ in chunks)
            if batch and weight + raw > budget:
                yield tuple(batch); batch, weight = [], 0
            batch.append((i, pos, tuple(chunks))); weight += raw
    if batch: yield tuple(batch)
