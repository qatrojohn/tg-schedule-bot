"""Render only built-in message templates; team-supplied values are inserted verbatim."""
from dataclasses import dataclass

from .strings import MESSAGES


@dataclass(frozen=True)
class Locale:
    code: str
    name: str
    date_format: str

    def __call__(self, key, **values):
        english, russian = MESSAGES[key]
        template = russian if self.code == "ru" else english
        return template.format(**values)

    @property
    def invitation_key(self):
        # Reuse the single invitation setting from the original Russian version.
        return "invitation" if self.code == "ru" else "invitation_" + self.code


EN = Locale("en", "English", "%Y-%m-%d")
RU = Locale("ru", "Русский", "%d.%m.%Y")
LANGUAGES = {locale.code: locale for locale in (EN, RU)}


def translated_pages(render, limit=3600):
    """Keep corresponding rows on one page even if the admin changes language between deliveries."""
    lines = {code: render(locale) for code, locale in LANGUAGES.items()}
    start, units = 0, 0

    def page(stop):
        return {code: "\n".join(rows[start:stop]).strip() for code, rows in lines.items()}

    count = len(lines[EN.code])
    if any(len(rows) != count for rows in lines.values()):
        raise ValueError("Each translation must contain the same logical rows")
    for index in range(count):
        size = 1 + max(len(rows[index].encode("utf-16-le")) // 2 for rows in lines.values())
        if units and units + size > limit:
            yield page(index)
            start, units = index, 0
        units += size
    if units:
        yield page(None)
