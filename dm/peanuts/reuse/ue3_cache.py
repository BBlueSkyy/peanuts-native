"""Checked legacy UE3 package and shader envelopes, shared by desktop and phone."""
import struct


def full_package(head, tag):
    """Whole-file UE3 compression; a normal package has a positive u16 version."""
    return (len(head) >= 16 and head[:4] == tag
            and struct.unpack_from('<I', head, 4)[0] in (0x20000, 0x80000))
