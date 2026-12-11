def encode_cyclic(s: str):
    """
    returns encoded string by cycling groups of three characters.
    """
    # split string to groups. Each of length 3.
    v1 = [s[(3 * i):min((3 * i + 3), len(s))] for i in range((len(s) + 2) // 3)]
    # cycle elements in each group. Unless group has fewer elements than 3.
    v1 = [(v2[1:] + v2[0]) if len(v2) == 3 else v2 for v2 in v1]
    return "".join(v1)


def decode_cyclic(s: str):
    return encode_cyclic(encode_cyclic(s))
