"""Offline DOM regression checks. All requests are intercepted."""
import pytest

import online_beeline as site
import test_universal2 as driver


@pytest.fixture
def landing(page):
    def load(body):
        page.route("**/*", lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=body))
        page.goto(site.ROOT)
        return page
    return load


def test_wordpress_keeps_legacy_fields(landing):
    page = landing('<form><input class="checkaddress_address_street"></form>')
    assert site.version(page) == "WordPress"
    assert driver.form_config_for_page(page, "connection")["phone"] == ".connection_address_phone"


def test_next_regular_city_opener_is_not_a_region_popup(landing):
    page = landing("""
        <main><form>
          <button type="button" aria-label="Город" onclick="void 0">Москва</button>
          <input aria-label="Улица"><input aria-label="Дом"><input type="tel">
        </form></main>
        <button aria-haspopup="dialog" aria-label="Москве — выбрать город">Москве</button>
        <div role="dialog" aria-label="Выбор региона" hidden>Москва</div>
    """)
    assert site.version(page) == "Next"
    page._online_beeline_next = True
    site.ready(page)
    assert driver.detect_visible_region_popup(page) is None
    page.locator("[role=dialog]").evaluate("n => n.hidden = false")
    assert driver.detect_visible_region_popup(page) == "Выбор региона"


def test_banner_and_card_are_distinct_even_with_the_same_button_text(landing):
    page = landing("""
        <button>подключить</button>
        <form><button>подключить</button></form>
        <article><h3>A</h3><button>подключить</button></article>
        <article><h3>B</h3><button>подключить</button></article>
        <article><h3>C</h3><button>подключить</button></article>
    """)
    items = site.entries(page, driver.POPUP_MAX_BUTTONS_PER_TEXT)
    assert [item["title"] for item in items] == ["", "A", "B"]
    assert [item["card"] for item in items] == [False, True, True]


def test_no_false_confirmation_from_query_or_other_host():
    assert site.THANKS.match(site.ROOT + "thanks/?thanks_variant=2")
    assert not site.THANKS.match(site.ROOT + "?return=/thanks")
    assert not site.THANKS.match("https://example.org/thanks")


def test_next_core_opens_each_entry_once_and_returns_from_thanks(page, monkeypatch):
    records = []
    monkeypatch.setattr(driver, "_append_submitted_lead_record", records.append)
    monkeypatch.setattr(driver, "send_step_alert", lambda *args: None)
    monkeypatch.setattr(driver, "PHONE_INPUT_DELAY_MS", 1)
    monkeypatch.setattr(driver, "REALLY_SUBMIT", True)
    form = """
        <form onsubmit="event.preventDefault(); location.href='/thanks'">
          <button aria-label="Город" type=button onclick="picker.hidden=false">Москва</button>
          <input aria-label="Улица"><input aria-label="Дом">
          <input aria-label="Мобильный телефон" type=tel>
          <ul aria-label="Подсказки улиц"><li><button type=button>Улица</button></li></ul>
          <ul aria-label="Подсказки домов"><li><button type=button>Дом</button></li></ul>
          <button type=submit>Отправить</button>
          <button type=button aria-pressed=true>в квартиру</button>
        </form>"""
    home = """
        <main>FORM</main>
        <div role=dialog aria-label="Выбор региона" id=picker hidden>
          <input aria-label="Поиск города"><button onclick="picker.hidden=true">Москва</button>
        </div>
        <button aria-label="Москве — выбрать город">Москве</button>
        <button onclick="modal.hidden=false">Подключить</button>
        <article><h3>A</h3><button onclick="showCard('A')">Подключить</button></article>
        <article><h3>B</h3><button onclick="showCard('B')">Подключить</button></article>
        <div id=modal role=dialog hidden><h2></h2>FORM</div>
        <script>
          function showCard(title) {
            modal.querySelector('h2').textContent = title;
            modal.hidden = false;
          }
        </script>""".replace("FORM", form)
    visits = []

    def intercept(route):
        visits.append(route.request.url)
        pages = {site.ROOT: home, site.ROOT + "thanks": '<a href="/">На главную</a>'}
        route.fulfill(content_type="text/html; charset=utf-8", body=pages[route.request.url])

    page.route("**/*", intercept)
    driver.run_site_scenario(page, {"base_url": site.ROOT, "city_name": "Москва", "_service_mode": "core"})
    assert visits.count(site.ROOT + "thanks") == 3
    assert page.url == site.ROOT
    assert [r["scenario"] for r in records] == ["popup — Баннер", "popup — A", "popup — B"]
    assert all(r["phone"] == driver.PHONE_TEST_VALUE for r in records)
