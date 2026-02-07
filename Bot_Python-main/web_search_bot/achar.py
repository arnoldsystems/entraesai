import re


def force_remove_cookie_dialog(page):
    """
    Force-removes cookie consent overlays that intercept pointer events.
    This is more reliable than clicking accept buttons.
    """
    try:
        page.evaluate("""
        () => {
            const selectors = [
                '[role="dialog"]',
                '[aria-describedby*="cookie" i]',
                '[aria-labelledby*="cookie" i]',
                '[class*="cookie" i]',
                '[id*="cookie" i]',
                '[class*="consent" i]',
                '[id*="consent" i]'
            ];

            selectors.forEach(sel => {
                document.querySelectorAll(sel).forEach(el => el.remove());
            });

            // Remove backdrops & pointer blockers
            document.querySelectorAll('[class*="backdrop" i]').forEach(el => el.remove());
            document.body.style.pointerEvents = "auto";
        }
        """)
        page.wait_for_timeout(300)
        print("[COOKIE] Cookie dialog force-removed")
    except Exception as e:
        print(f"[COOKIE] Removal warning: {e}")


def search_and_scroll(page, search_term):
    """
    Finds a search field, performs a search, scrolls the page,
    and checks whether the term exists in valid contexts.

    Returns:
        (search_field_found: bool, term_found: bool)
    """

    # 🔥 SAFETY CHECK
    if page.is_closed():
        return False, False

    # 🔥 ALWAYS nuke cookie overlays first
    force_remove_cookie_dialog(page)

    search_selectors = [
        'input[type="search"]',
        'input[placeholder*="search" i]',
        'input[placeholder*="busca" i]',
        'input[placeholder*="pesquisa" i]',
        'input[aria-label*="search" i]',
        'input[name="q"]',
        'input[name*="search" i]',
        '[role="search"] input',
        'form[role="search"] input',
        '.search input',
        '#search input',
        'textarea[aria-label*="search" i]',
        '[role="combobox"]'
    ]

    escaped_term = re.escape(search_term)

    negative_phrases = [
        rf"(não|não encontramos|0 resultados).*{escaped_term}",
        rf"nenhum (resultado|item).*{escaped_term}",
        rf"sem resultados.*{escaped_term}",
        rf"no (results|items).*{escaped_term}",
        rf"(couldn't|didn't) find.*{escaped_term}",
        rf"0 results for.*{escaped_term}",
        "no items found",
        "nothing found",
        "out of stock",
        "not found"
    ]

    page.wait_for_timeout(1000)

    for selector in search_selectors:
        if page.is_closed():
            return False, False

        try:
            elements = page.locator(selector)
            count = elements.count()

            if count == 0:
                continue

            for i in range(count):
                try:
                    if page.is_closed():
                        return False, False

                    element = elements.nth(i)

                    if not element.is_visible():
                        continue

                    element.scroll_into_view_if_needed()
                    element.click(timeout=3000, force=True)
                    element.fill(search_term, timeout=3000)
                    page.keyboard.press("Enter")

                    page.wait_for_load_state("load", timeout=5000)

                    # Scroll page
                    previous_height = 0
                    for _ in range(30):
                        page.keyboard.press("PageDown")
                        page.wait_for_timeout(600)
                        new_height = page.evaluate("document.body.scrollHeight")
                        if new_height == previous_height:
                            break
                        previous_height = new_height

                    page_text = page.inner_text("body").lower()

                    # Negative detection
                    for phrase in negative_phrases:
                        if re.search(phrase, page_text, flags=re.IGNORECASE):
                            return True, False

                    # Positive context detection
                    valid_contexts = [
                        '.product', '.item', '.card',
                        '.product-item', '.listing',
                        '.description', '.content',
                        'article', 'section', 'main'
                    ]

                    for context in valid_contexts:
                        locator = page.locator(
                            f"{context}:has-text('{search_term}')"
                        )
                        for j in range(locator.count()):
                            if locator.nth(j).is_visible():
                                return True, True

                    return True, False

                except Exception as e:
                    print(f"[search_and_scroll] Element error: {e}")
                    continue

        except Exception as e:
            print(f"[search_and_scroll] Selector error: {e}")
            continue

    return False, False


def handle_cep_prompt(page, default_cep="22071-001"):
    """
    Detects and fills ZIP/CEP fields when required.
    Safe to call; fails silently.
    """
    if page.is_closed():
        return False

    selectors = [
        'input[id*="cep" i]',
        'input[name*="cep" i]',
        'input[placeholder*="cep" i]',
        '#cep'
    ]

    for selector in selectors:
        try:
            field = page.locator(selector).first
            if field.is_visible(timeout=2000):
                field.fill(default_cep)

                for btn in ['button[type="submit"]', 'button:has-text("Confirm")']:
                    try:
                        b = page.locator(btn).first
                        if b.is_visible():
                            b.click()
                            page.wait_for_timeout(800)
                            return True
                    except Exception:
                        continue
        except Exception:
            continue

    return False
