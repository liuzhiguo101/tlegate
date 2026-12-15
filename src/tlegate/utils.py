"""
Mod-112 checksum and field formatting utilities.
"""

def compute_checksum(line: str) -> int:
    """
    Compute TLE line checksum using mod-112 rule:
    Sum all digits; minus signs count as 1; all other non-digits count as 0.
    Modulo 10.
    """
    total = 0
    for char in line[:-1]:
        if char.isdigit():
            total += int(char)
        elif char == '-':
            total += 1
    return total % 10

def parse_scientific_notation(s: str) -> float:
    """
    Parse TLE scientific notation format like ' 12345-3' meaning 0.12345e-3 or similar.
    """
    s = s.strip()
    if not s:
        return 0.0

    sign = 1.0
    if s.startswith('-'):
        sign = -1.0
        s = s[1:]
    elif s.startswith('+'):
        s = s[1:]

    if '.' in s:
        return sign * float(s)

    if len(s) >= 2 and s[-2] in ('+', '-'):
        exp_sign = 1 if s[-2] == '+' else -1
        try:
            exp = int(s[-1]) * exp_sign
            m_str = s[:-2]
            if m_str:
                m_val = float(m_str) / (10 ** len(m_str))
                return sign * m_val * (10 ** exp)
        except ValueError:
            pass

    try:
        return sign * float(s)
    except ValueError:
        return 0.0
