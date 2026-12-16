import time
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

URL = "https://www.nrj.fr/nrj-hits"
CHALLENGE_TITLES = ("just a moment", "checking your browser", "attention required", "access denied")


def is_challenge_title(title: str) -> bool:
    t = (title or "").strip().lower()
    return any(marker in t for marker in CHALLENGE_TITLES)


def extract_nrj_hits_stream(url: str = URL, timeout_sec: int = 90, headless: bool = True) -> dict:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ],
        )
        context = browser.new_context(
            locale="fr-FR",
            timezone_id="Europe/Paris",
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
        )
        page = context.new_page()
        page.set_default_timeout(30000)

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            deadline = time.monotonic() + timeout_sec
            last_title = ""

            while time.monotonic() < deadline:
                try:
                    last_title = page.title() or ""
                except Exception:
                    last_title = ""

                player_el = page.locator('[data-controller="jwplayer-live"]').first
                if not is_challenge_title(last_title) and player_el.count() > 0:
                    m3u8_url = player_el.get_attribute("data-jwplayer-live-file-value")
                    token = player_el.get_attribute("data-jwplayer-live-token-value")
                    protected = player_el.get_attribute("data-jwplayer-live-protected-value")

                    if m3u8_url:
                        final_url = (
                            f"{m3u8_url}?{token}"
                            if token and "?" not in m3u8_url
                            else m3u8_url
                        )
                        return {
                            "m3u8_url": m3u8_url,
                            "token": token,
                            "signed_url": final_url,
                            "protected": protected,
                        }

                page.wait_for_timeout(1500)

            snippet = ""
            try:
                snippet = (page.content() or "")[:400].replace("\n", " ")
            except Exception:
                pass

            raise TimeoutError(
                f"Zaman aşımı ({timeout_sec}s). Son title='{last_title}', url='{page.url}', html='{snippet}'"
            )
        except PlaywrightTimeoutError as exc:
            raise TimeoutError(f"Sayfa yükleme zaman aşımı: {exc}") from exc
        finally:
            context.close()
            browser.close()


if __name__ == "__main__":
    data = extract_nrj_hits_stream(headless=True)
    print("M3U8 URL  :", data["m3u8_url"])
    print("Token     :", data["token"])
    print("Signed URL:", data["signed_url"])
