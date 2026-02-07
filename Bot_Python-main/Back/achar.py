# Back/achar.py

import re


def handle_cookies(page):
    """
    Attempts to close common cookie / consent banners.
    Safe to call multiple times.
    """
    cookie_selectors = [
        'button:has-text("Accept")',
        'button:has-text("Accept all")',
        'button:has-text("I agree")',
        'button:has-text("Agree")',
        'button:has-text("Aceitar")',
        'button:has-text("Concordo")',
        '[aria-label*="accept" i]',
        '[id*="accept" i]'
    ]

    for selector in cookie_selectors:
        try:
            buttons = page.locator(selector)
            for i in range(buttons.count()):
                btn = buttons.nth(i)
                if btn.is_visible(timeout=1500):
                    btn.click(timeout=1500)
                    page.wait_for_timeout(400)
                    print("[INFO] Cookie banner dismissed")
        except Exception:
            continue


def search_and_scroll(page, search_term):
    """
    Finds a search bar, performs a search, scrolls the page,
    and checks whether the search term appears in valid content.

    Returns:
        (search_field_found: bool, term_found: bool)
    """

    search_selectors = [
        'input[type="search"]',
        'input[placeholder*="search" i]',
        'input[placeholder*="busca" i]',
        'input[placeholder*="pesquisa" i]',
        'input[aria-label*="search" i]',
        'input[aria-label*="busca" i]',
        'input[name="q"]',
        'input[name="query"]',
        'input[name*="search" i]',
        'input[id*="search" i]',
        'input[class*="search" i]',
        '[role="search"] input',
        'form[role="search"] input',
        'form[action*="search"] input',
        '.search input',
        '.searchbox input',
        '.search-box input',
        '.searchBar input',
        '.search-bar input',
        '#search input',
        '#searchbox input',
        '#search-box input',
        'textarea[aria-label*="search" i]'
    ]

    print(f"[INFO] Looking for search bar to enter: {search_term}")

    # Always clear cookie dialogs first
    handle_cookies(page)
    page.wait_for_timeout(1000)

    escaped_term = re.escape(search_term)

    for selector in search_selectors:
        try:
            elements = page.locator(selector)
            if elements.count() == 0:
                continue

            print(f"[INFO] Trying selector: {selector}")

            for i in range(elements.count()):
                try:
                    element = elements.nth(i)
                    if not element.is_visible():
                        continue

                    element.scroll_into_view_if_needed()
                    element.click(timeout=3000)
                    element.fill(search_term, timeout=3000)
                    page.keyboard.press("Enter")

                    page.wait_for_timeout(2000)

                    # Scroll page naturally
                    previous_height = 0
                    for _ in range(20):
                        page.keyboard.press("PageDown")
                        page.wait_for_timeout(500)
                        height = page.evaluate("document.body.scrollHeight")
                        if height == previous_height:
                            break
                        previous_height = height

                    print("[INFO] Scroll completed")

                    # Validate term presence in meaningful content
                    valid_contexts = [
                        '.product', '.item', '.card',
                        '.description', '.content',
                        '.search-result', '.listing',
                        'article', 'section', 'main'
                    ]

                    for context in valid_contexts:
                        locator = page.locator(
                            f"{context}:has-text('{search_term}')"
                        )
                        if locator.count() > 0:
                            for j in range(locator.count()):
                                if locator.nth(j).is_visible():
                                    print("[INFO] Term found in valid context")
                                    return True, True

                    print("[INFO] Search field found, term not found")
                    return True, False

                except Exception as e:
                    print(f"[WARN] Element {i} failed: {e}")
                    continue

        except Exception as e:
            print(f"[WARN] Selector failed {selector}: {e}")
            continue

    print("[INFO] Search bar not found")
    return False, False
