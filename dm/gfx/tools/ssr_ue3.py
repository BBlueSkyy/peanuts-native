# An Unreal Engine 3 global shader cache (BMSG) or package (ue3_body, ue3_shaders: Batman: Arkham Knight).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, b'BMSG'), (0, bytes.fromhex('c1832a9e')))
JOB = None


def takes(ss, path, rel, head, args):
    return head[:4] == b'BMSG' or ss.ue3_package(head)   # a package: the tag and a positive file version (UE3)


def scan(ss, path, rel, head, args, found, trees):
    ss.ue3_file_shaders(path, '/' + rel, found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
