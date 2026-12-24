"""online-beeline.ru desktop A/B forms and Next navigation."""
import re

from playwright.sync_api import expect

ROOT = "https://online-beeline.ru/"
ADDRESS = 'form:has(input[aria-label="Улица"]):has(input[aria-label="Дом"]):has(input[type=tel])'
INLINE = "main " + ADDRESS
DIALOG = '[role=dialog]:visible:has(' + ADDRESS + ')'
CONNECTION = {
    "street": 'input[aria-label="Улица"]',
    "house": 'input[aria-label="Дом"]',
    "phone": 'input[aria-label="Мобильный телефон"]',
    "submit": "button[type=submit]",
}
THANKS = re.compile(r"^https://online-beeline\.ru/thanks/?(?:[?#].*)?$")


def version(page):
    expect(page).to_have_url(ROOT)
    legacy = page.locator("form .checkaddress_address_street:visible").first
    modern = page.locator(INLINE).filter(visible=True).first
    legacy.or_(modern).first.wait_for(state="visible", timeout=15000)
    if legacy.is_visible() == modern.is_visible():
        raise AssertionError("Не удалось определить версию online-beeline.ru")
    return "Next" if modern.is_visible() else "WordPress"


def ready(page):
    page.wait_for_function(
        """css => {
            const form = [...document.querySelectorAll(css)].find(x => x.getClientRects().length);
            return typeof form?.querySelector('button[aria-label="Город"]')?.onclick === 'function';
        }""", arg=INLINE, timeout=15000)
    for title in ("да", "ок"):
        banner = page.get_by_role("button", name=re.compile(f"^{title}$", re.I)).filter(visible=True)
        if banner.count() == 1:
            banner.click(timeout=5000)
            expect(banner).to_have_count(0, timeout=5000)
    return page.locator(INLINE).filter(visible=True).first


def choose_city(page, city):
    control = ready(page).get_by_role("button", name="Город", exact=True)
    control.click(timeout=6000)
    dialog = page.get_by_role("dialog", name="Выбор региона", exact=True)
    dialog.get_by_label("Поиск города", exact=True).fill(city)
    dialog.get_by_text(city, exact=True).click(timeout=10000)
    expect(dialog).to_be_hidden()
    expect(control).to_have_text(city)


def _buttons(page):
    return page.get_by_role("button", name=re.compile("^подключить$", re.I)).filter(visible=True)


def entries(page, limit):
    buttons = _buttons(page)
    buttons.first.wait_for(state="visible", timeout=10000)
    items = buttons.evaluate_all("""nodes => nodes.flatMap((b, index) => {
        if (b.disabled || b.closest(
            'form, [role=dialog], .open-popup-mobile, .button-mobile-application, .button-mobile, .mobile_connection_address_button'
        )) return [];
        const card = b.closest('article');
        return [{index, card: !!card, title: card?.querySelector('h3')?.innerText.trim() || ''}];
    })""")[:limit]
    if not any(item["card"] for item in items) or not any(not item["card"] for item in items):
        raise AssertionError("Next: не найдены баннер или карточки подключения")
    return items


def open_entry(page, entry, city):
    button = _buttons(page).nth(entry["index"])
    if entry["card"]:
        expect(button.locator("xpath=ancestor::article[1]//h3")).to_have_text(entry["title"])
    else:
        expect(button.locator("xpath=ancestor::article")).to_have_count(0)
    expect(page.locator(DIALOG)).to_have_count(0)
    button.click(timeout=10000)
    dialog = page.locator(DIALOG)
    expect(dialog).to_be_visible(timeout=10000)
    if entry["title"]:
        expect(dialog).to_contain_text(entry["title"])
    form = dialog.locator(ADDRESS)
    if not entry["card"]:
        expect(form.locator('button[aria-pressed=true]')).to_have_text(re.compile("^в квартиру$", re.I))
    expect(form.get_by_role("button", name="Город", exact=True)).to_have_text(city)
    return form


def fill(form, street, house, phone, delay):
    for key, label, value in (("street", "улиц", street), ("house", "домов", house)):
        field = form.locator(CONNECTION[key])
        expect(field).to_be_enabled(timeout=10000)
        field.fill(value)
        form.locator(f'ul[aria-label="Подсказки {label}"] li button').first.click(timeout=10000)
        expect(field).not_to_have_value("")
    number = form.locator(CONNECTION["phone"])
    number.click()
    number.press_sequentially(phone, delay=delay)
    number.blur()
    if re.sub(r"\D", "", number.input_value()) not in (phone, "7" + phone):
        raise AssertionError("Next: номер не совпадает с тестовым после применения маски")
    expect(form.locator(CONNECTION["submit"])).to_be_enabled()


def close(page):
    dialog = page.locator(DIALOG)
    dialog.get_by_role("button", name="Закрыть", exact=True).click()
    expect(dialog).to_have_count(0)


def business(page, city):
    page.locator('header a[href^="/business"]:visible').first.click(timeout=8000)
    expect(page).to_have_url(re.compile(r"^https://online-beeline\.ru/business/?(?:[?#].*)?$"), timeout=15000)
    form = ready(page)
    expect(form.locator('button[aria-pressed=true]')).to_have_text(re.compile("^для бизнеса$", re.I))
    expect(form.get_by_role("button", name="Город", exact=True)).to_have_text(city)
    expect(form.locator(CONNECTION["submit"])).to_be_visible()
