"""Capabilities required by builtins left in translated Vulkan modules."""


def geometry_viewport(m, spv):
    """A geometry ViewportIndex requires MultiViewport (or an equivalent cap).

    Ryujinx's geometry path declares Geometry but omits MultiViewport. Preserve
    the builtin and all instructions; add only the missing core declaration.
    """
    if not hasattr(m, 'ins'):
        # The native backend owns its instruction storage. Use the established
        # per-module Python retry only when this declaration is actually missing.
        import vk_android_spv as python_spv
        probe = python_spv.Module(m.data())
        if geometry_viewport(probe, python_spv):
            raise spv.Fallback('geometry_viewport')
        return []
    if m.model != 'gs' or set(m.caps) & {57, 70, 5254}:
        return []
    direct = any(d.get(spv.DEC_BUILTIN) == [10] for d in m.decos.values())
    member = any(len(x) >= 5 and x[0] & 0xffff == spv.OP_MEMBER_DECORATE
                 and x[3:5] == [spv.DEC_BUILTIN, 10] for x in m.ins)
    if not direct and not member:
        return []
    at = max(i for i, x in enumerate(m.ins) if x[0] & 0xffff == spv.OP_CAPABILITY) + 1
    m.ins.insert(at, [2 << 16 | spv.OP_CAPABILITY, 57])
    m.index()
    return ['MultiViewport']
