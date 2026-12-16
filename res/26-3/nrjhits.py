import time
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

URL = "https://www.nrj.fr/nrj-hits"
CHALLENGE_MARKERS = ("just a moment", "checking your browser", "attention required")


def is_cloudflare_challenge(page) -> bool:
    try:
        title = (page.title() or "").lower()
        body_text = (page.inner_text("body") or "").lower()
    except Exception:
        return True
    combined = f"{title}\n{body_text}"
    return any(marker in combined for marker in CHALLENGE_MARKERS)


def extract_nrj_hits_stream(url: str = URL, timeout_sec: int = 45, headless: bool = True) -> dict:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )
        context = browser.new_context(
            locale="fr-FR",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()
        page.set_default_timeout(timeout_sec * 1000)

        try:
            page.goto(url, wait_until="domcontentloaded")
            deadline = time.monotonic() + timeout_sec

            # Cloudflare "Just a moment..." ekranı geçene kadar bekle
            while time.monotonic() < deadline:
                player_el = page.locator('[data-controller="jwplayer-live"]').first
                has_player = player_el.count() > 0

                if not is_cloudflare_challenge(page) and has_player:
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

                page.wait_for_timeout(1000)

            raise TimeoutError("Cloudflare doğrulaması veya player elementi zaman aşımına uğradı.")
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
