import re

from .models import ProductReview

EMAIL_PATTERN = re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.IGNORECASE)
LINK_PATTERN = re.compile(
    r'\b(?:https?://|www\.)\S+|\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|kz|ru)\b',
    re.IGNORECASE,
)
CARD_PATTERN = re.compile(r'(?<!\d)(?:\d[ -]?){13,19}(?!\d)')
PHONE_PATTERN = re.compile(r'(?<!\w)\+?\d(?:[\s().-]*\d){7,14}(?!\w)')
PROFANITY_PATTERNS = (
    re.compile(r'\b(?:fuck|shit|bitch|asshole|cunt|motherfucker)\w*\b', re.IGNORECASE),
    re.compile(r'(?<!\w)(?:бля\w*|сука|хуй\w*|пизд\w*|еб\w*|мудак\w*)(?!\w)', re.IGNORECASE),
    re.compile(r'(?<!\w)(?:боқ\w*|қотақ\w*)(?!\w)', re.IGNORECASE),
)


def _is_luhn_valid(number: str) -> bool:
    digits = [int(digit) for digit in number if digit.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def assess_review(comment: str) -> tuple[str, list[str]]:
    """Auto-approve routine feedback; keep objective risk signals for human review."""
    text = comment or ''
    flags = []

    if LINK_PATTERN.search(text):
        flags.append('Contains a link')
    if EMAIL_PATTERN.search(text):
        flags.append('Contains an email address')

    for match in CARD_PATTERN.finditer(text):
        if _is_luhn_valid(match.group()):
            flags.append('May contain payment card details')
    if not any(flag == 'May contain payment card details' for flag in flags):
        for match in PHONE_PATTERN.finditer(text):
            digits = sum(character.isdigit() for character in match.group())
            if 8 <= digits <= 15:
                flags.append('May contain a phone number')
                break

    if any(pattern.search(text) for pattern in PROFANITY_PATTERNS):
        flags.append('Contains profanity or abusive language')

    status = ProductReview.STATUS_PENDING if flags else ProductReview.STATUS_APPROVED
    return status, flags
