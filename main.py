import argparse
import logging
import random
import re
import time
from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from textwrap import shorten
from typing import Optional, Any

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
    Page,
    Locator,
)


# ==============================
# Configuration & Constants
# ==============================
DEFAULT_XPATH = "/html/body/div[2]/div[4]/form/div[1]/div[1]/div[2]/div[4]/div[2]/div[1]/div/ul/li[1]/span"
DEFAULT_QUERY = "ляззат танысбай"
TARGET_SUGGESTION_TEXT = "ляззат танысбай жена токаева"
CATEGORY_TEXT = "Оскорбление или унижение отдельных лиц"
THANK_YOU_REGEX = r"(Благодарим|Спасибо)[\s\S]*отзыв"
SUBMIT_TEXT = "Отправить"
CLOSE_TEXT = "Закрыть"
SUBMIT_XPATH = "/html/body/div[5]/div[2]/g-dialog-content/div[2]/div/div/div[5]/div[1]/div/div[2]/div[2]/div[6]/div/div/div/div/span"
CLOSE_XPATH = "/html/body/div[5]/div[2]/g-dialog-content/div[2]/div/div/div[5]/div[1]/div/div[2]/div[2]/div[4]/div[2]/g-raised-button/div"
LOGGER_NAME = "google_autocomplete"


@dataclass
class BrowserConfig:
    headless: bool = True
    viewport_width: int = 1366
    viewport_height: int = 900
    timezone_id: str = "Asia/Almaty"
    locale: str = "ru-RU"
    enable_trace: bool = False
    trace_output: Path = Path("trace.zip")

    @property
    def user_agent(self) -> str:
        return (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/126.0.0.0 Safari/537.36"
        )

    @property
    def extra_http_headers(self) -> dict:
        return {
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            "Sec-CH-UA": '"Not.A/Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
            "Sec-CH-UA-Platform": '"Windows"',
            "Sec-CH-UA-Mobile": "?0",
            "Upgrade-Insecure-Requests": "1",
        }


# ==============================
# Logging utilities
# ==============================

def setup_logging(level: str = "INFO") -> None:
    """Configure root logger formatting and level."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s %(levelname)-8s [%(name)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("playwright").setLevel(logging.WARNING)


def log_step(fn):
    """Decorator to log function start/finish, args, duration and exceptions."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(LOGGER_NAME)
        # Build a short args/kwargs preview to avoid huge logs
        def _preview(x: Any) -> str:
            try:
                return shorten(repr(x), width=120, placeholder="…")
            except Exception:
                return f"<{type(x).__name__}>"

        arg_preview = ", ".join(_preview(a) for a in args[1:])  # skip self/page-like first arg
        kw_preview = ", ".join(f"{k}={_preview(v)}" for k, v in kwargs.items())
        joined = ", ".join(filter(None, [arg_preview, kw_preview]))
        logger.debug("→ %s(%s)", fn.__name__, joined)
        t0 = time.perf_counter()
        try:
            result = fn(*args, **kwargs)
            dt = (time.perf_counter() - t0) * 1000
            logger.debug("✓ %s done in %.1f ms → %s", fn.__name__, dt, _preview(result))
            return result
        except Exception:
            dt = (time.perf_counter() - t0) * 1000
            logger.exception("✗ %s failed after %.1f ms", fn.__name__, dt)
            raise
    return wrapper


def locator_info(locator: Locator) -> str:
    """Best-effort summary about a locator (visibility + bbox)."""
    try:
        visible = locator.is_visible(timeout=100)  # quick check
    except Exception:
        visible = False
    try:
        bb = locator.bounding_box(timeout=800)
        bb_str = (
            f"bbox={{x:{bb['x']:.1f}, y:{bb['y']:.1f}, w:{bb['width']:.1f}, h:{bb['height']:.1f}}}"
            if bb
            else "bbox=None"
        )
    except Exception:
        bb_str = "bbox=<error>"
    return f"visible={visible}, {bb_str}, repr={shorten(repr(locator), 80, placeholder='…')}"


# ==============================
# Human-like helpers
# ==============================

@log_step
def wait_random(page: Page, a: int, b: int) -> None:
    """Pause for a random time between a and b milliseconds."""
    delay = random.randint(a, b)
    logging.getLogger(LOGGER_NAME).debug("wait_random: %d ms", delay)
    page.wait_for_timeout(delay)


@log_step
def human_mouse_jitter(page: Page, x: float, y: float, *, times: int = 2) -> None:
    """Add small mouse jitters around (x,y) to simulate human movement."""
    logger = logging.getLogger(LOGGER_NAME)
    for i in range(max(0, times)):
        jx = x + random.uniform(-6, 6)
        jy = y + random.uniform(-6, 6)
        steps = random.randint(4, 10)
        logger.debug("jitter #%d: to (%.1f, %.1f) steps=%d", i + 1, jx, jy, steps)
        page.mouse.move(jx, jy, steps=steps)
        wait_random(page, 40, 120)


@log_step
def move_mouse_to_center_with_jitter(page: Page, locator: Locator, *, times: int = 2) -> bool:
    """Move mouse to the element's center and jitter a bit. Returns True on success."""
    logger = logging.getLogger(LOGGER_NAME)
    try:
        try:
            locator.scroll_into_view_if_needed(timeout=4000)
            logger.debug("scroll_into_view: %s", locator_info(locator))
        except Exception:
            logger.debug("scroll_into_view: skipped (exception)")
        bb = locator.bounding_box(timeout=1200)
        logger.debug("bounding_box: %s", bb)
        if not bb:
            return False
        cx = bb["x"] + bb["width"] * random.uniform(0.35, 0.65)
        cy = bb["y"] + bb["height"] * random.uniform(0.35, 0.65)
        steps = random.randint(8, 18)
        logger.debug("move mouse to center: (%.1f, %.1f) steps=%d", cx, cy, steps)
        page.mouse.move(cx, cy, steps=steps)
        human_mouse_jitter(page, cx, cy, times=times)
        return True
    except Exception:
        logger.exception("move_mouse_to_center_with_jitter: error")
        return False


@log_step
def human_click(page: Page, locator: Locator, *, jitter_times: int = 2, timeout: int = 4000) -> bool:
    """Try a natural mouse down/up click; then fall back to force click and JS click."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.debug("human_click target: %s", locator_info(locator))
    try:
        if move_mouse_to_center_with_jitter(page, locator, times=jitter_times):
            page.mouse.down()
            wait_random(page, 40, 120)
            page.mouse.up()
            return True
        try:
            logger.debug("fallback: locator.click(force=True)")
            locator.click(timeout=timeout, force=True)
            return True
        except Exception:
            logger.debug("fallback: locator.click failed")
        try:
            logger.debug("fallback: JS el.click()")
            locator.evaluate("el => el.click()")
            return True
        except Exception:
            logger.debug("fallback: JS click failed")
            return False
    except Exception:
        logger.exception("human_click: error")
        return False


# ==============================
# DOM utilities
# ==============================

@log_step
def first_visible(page: Page, *queries: str, timeout: int = 2000) -> Optional[Locator]:
    """Return the first visible locator matching any query, or None if none are visible."""
    logger = logging.getLogger(LOGGER_NAME)
    for q in queries:
        try:
            loc = page.locator(q).first
            if loc.is_visible(timeout=timeout):
                logger.debug("first_visible matched: %r → %s", q, locator_info(loc))
                return loc
            logger.debug("query visible? no: %r", q)
        except Exception:
            logger.debug("query failed: %r", q)
            continue
    logger.debug("first_visible: none matched")
    return None


@log_step
def wait_visible(loc: Locator, timeout: int = 5000) -> bool:
    logger = logging.getLogger(LOGGER_NAME)
    try:
        loc.wait_for(state="visible", timeout=timeout)
        logger.debug("wait_visible OK → %s", locator_info(loc))
        return True
    except PlaywrightTimeoutError:
        logger.debug("wait_visible TIMEOUT → %s", locator_info(loc))
        return False


# ==============================
# Page-level actions (read like prose)
# ==============================

@log_step
def open_google(page: Page) -> None:
    page.goto("https://www.google.com/?hl=ru", wait_until="domcontentloaded")


@log_step
def attach_debug_listeners(page: Page) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    page.on("console", lambda msg: logger.debug("console[%s]: %s", msg.type, msg.text))
    page.on("pageerror", lambda exc: logger.debug("pageerror: %s", exc))
    page.on("request", lambda req: logger.debug("request: %s %s", req.method, req.url))
    page.on("response", lambda res: logger.debug("response: %s %s %s", res.request.method, res.status, res.url))


@log_step
def accept_consent_if_prompted(page: Page) -> None:
    consent = first_visible(
        page,
        "#L2AGLb",
        "button:has-text('I agree')",
        "button:has-text('Согласен')",
        "button:has-text('Принимаю')",
    )
    if consent:
        try:
            consent.click()
        except Exception:
            logging.getLogger(LOGGER_NAME).debug("consent click failed—ignored")


@log_step
def find_search_box(page: Page, xpath: str) -> Locator:
    """Return the search box locator, using xpath first, then name fallback."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.debug("find_search_box: xpath=%r", xpath)
    box = page.locator(f"xpath={xpath}")
    if not wait_visible(box, timeout=5000):
        box = page.locator("textarea[name='q']")
        wait_visible(box, timeout=8000)
    return box


@log_step
def focus_search_box_humanly(page: Page, search_box: Locator) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    bb = search_box.bounding_box(timeout=1200)
    logger.debug("search_box bbox: %s", bb)
    if bb:
        start_x = bb["x"] + bb["width"] * random.uniform(0.35, 0.65)
        start_y = bb["y"] + bb["height"] * random.uniform(0.35, 0.65)
        steps = random.randint(8, 16)
        logger.debug("mouse move to (%.1f, %.1f) steps=%d", start_x, start_y, steps)
        page.mouse.move(start_x, start_y, steps=steps)
        for i in range(random.randint(2, 4)):
            jitter_x = start_x + random.uniform(-5, 5)
            jitter_y = start_y + random.uniform(-5, 5)
            steps = random.randint(4, 10)
            logger.debug("hover jitter #%d → (%.1f, %.1f) steps=%d", i + 1, jitter_x, jitter_y, steps)
            page.mouse.move(jitter_x, jitter_y, steps=steps)
            wait_random(page, 40, 120)
    search_box.click()


@log_step
def type_query_humanly(page: Page, query: str) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    logger.debug("typing query: %r", query)
    for i, ch in enumerate(query):
        if ch == " " or random.random() < 0.06:
            wait_random(page, 120, 260)
        page.keyboard.type(ch)
        wait_random(page, 60, 180)
        if random.random() < 0.08 and ch.strip():
            logger.debug("correction at idx=%d char=%r", i, ch)
            page.keyboard.press("Backspace")
            wait_random(page, 80, 160)
            page.keyboard.type(ch)


@log_step
def wait_for_suggestions(page: Page) -> Optional[Locator]:
    suggestions = page.locator("[role='listbox']").first
    if not wait_visible(suggestions, timeout=6000):
        page.wait_for_timeout(600)
    return suggestions if suggestions else None


@log_step
def hover_over_first_suggestion(page: Page) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    try:
        first_item = page.locator("[role='listbox'] li, [role='listbox'] div[role='option']").first
        if first_item.is_visible(timeout=1000):
            ib = first_item.bounding_box(timeout=1200)
            logger.debug("first suggestion bbox: %s", ib)
            if ib:
                cx = ib["x"] + ib["width"] * random.uniform(0.3, 0.7)
                cy = ib["y"] + ib["height"] * random.uniform(0.3, 0.7)
                steps = random.randint(10, 20)
                logger.debug("mouse move over suggestion: (%.1f, %.1f) steps=%d", cx, cy, steps)
                page.mouse.move(cx, cy, steps=steps)
                for i in range(random.randint(2, 5)):
                    jx = cx + random.uniform(-6, 6)
                    jy = cy + random.uniform(-6, 6)
                    steps = random.randint(5, 12)
                    logger.debug("suggestion hover jitter #%d → (%.1f, %.1f) steps=%d", i + 1, jx, jy, steps)
                    page.mouse.move(jx, jy, steps=steps)
                    wait_random(page, 60, 140)
    except Exception:
        logger.debug("hover_over_first_suggestion: skipped due to exception", exc_info=True)


@log_step
def open_complaint_panel(page: Page) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    complaint = None
    try:
        complaint = page.get_by_text("Пожаловаться на неприемлемые подсказки", exact=False).first
        complaint.wait_for(state="visible", timeout=4000)
        logger.debug("complaint link (preferred) visible: %s", locator_info(complaint))
    except PlaywrightTimeoutError:
        try:
            complaint = page.locator(
                "xpath=/html/body/div[2]/div[4]/form/div[1]/div[1]/div[2]/div[5]/div/div"
            )
            complaint.wait_for(state="visible", timeout=4000)
            logger.debug("complaint link (fallback) visible: %s", locator_info(complaint))
        except PlaywrightTimeoutError:
            logger.debug("complaint link not found")
            complaint = None
    if complaint is not None:
        human_click(page, complaint, jitter_times=2, timeout=4000)
        wait_random(page, 300, 600)


@log_step
def pick_target_suggestion(page: Page, text: str) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    target_item = None
    try:
        target_item = page.locator(
            f"li:has-text(\"{text}\"), div[role='option']:has-text(\"{text}\")"
        ).first
        target_item.wait_for(state="visible", timeout=4000)
        logger.debug("target suggestion (preferred) visible: %s", locator_info(target_item))
    except PlaywrightTimeoutError:
        try:
            target_item = page.locator(
                "xpath=/html/body/div[2]/div[4]/form/div[1]/div[1]/div[2]/div[4]/div[2]/div[1]/div/ul/li[8]/span"
            )
            target_item.wait_for(state="visible", timeout=4000)
            logger.debug("target suggestion (fallback) visible: %s", locator_info(target_item))
        except PlaywrightTimeoutError:
            logger.debug("target suggestion not found")
            target_item = None
    if target_item is not None:
        human_click(page, target_item, jitter_times=2, timeout=4000)
        wait_random(page, 300, 600)


@log_step
def wait_for_complaint_dialog(page: Page) -> Optional[Locator]:
    logger = logging.getLogger(LOGGER_NAME)
    dialog = None
    try:
        dialog = page.locator("g-dialog-content, g-dialog, div[role='dialog']").first
        dialog.wait_for(state="visible", timeout=6000)
        logger.debug("complaint dialog visible: %s", locator_info(dialog))
    except PlaywrightTimeoutError:
        logger.debug("complaint dialog not visible")
        dialog = None
    return dialog


@log_step
def choose_category(dialog: Optional[Locator], page: Page, category_text: str) -> None:
    """Click the category either in a top-level dialog or inside iframe/shadow-DOM.
    We search across: (1) provided dialog, (2) all frames (by URL hint), (3) main page with :light() shadow piercing.
    """
    logger = logging.getLogger(LOGGER_NAME)

    # ---------- Try top-level dialog (legacy path)
    if dialog is not None:
        category_button = None
        try:
            category_button = dialog.get_by_role("button", name=category_text, exact=True).first
            category_button.wait_for(state="visible", timeout=4000)
            logger.debug("category button (exact, top-level) visible: %s", locator_info(category_button))
        except PlaywrightTimeoutError:
            try:
                category_button = dialog.locator(
                    "category-label",
                    has_text=re.compile(r"Оскорбление.*унижение", re.I),
                ).locator("[role='button']").first
                category_button.wait_for(state="visible", timeout=4000)
                logger.debug("category button (regex, top-level) visible: %s", locator_info(category_button))
            except PlaywrightTimeoutError:
                try:
                    category_button = page.locator(
                        "xpath=/html/body/div[5]/div[2]/g-dialog-content/div[2]/div/div/div[5]/div[1]/div/div[2]/div[2]/div[3]/div/category-list/div/category-label[5]/div/div"
                    )
                    category_button.wait_for(state="visible", timeout=4000)
                    logger.debug("category button (xpath, top-level) visible: %s", locator_info(category_button))
                except PlaywrightTimeoutError:
                    category_button = None
        if category_button is not None:
            human_click(page, category_button, jitter_times=2, timeout=4000)
            wait_random(page, 300, 700)
            return

    # ---------- Enumerate frames and look for feedback UI
    logger.debug("choose_category: kpfb url hash? %s", page.url)
    frames = page.frames
    for i, f in enumerate(frames):
        logger.debug("frame[%d]: url=%s name=%s", i, f.url, f.name)

    # Prefer a frame that clearly belongs to KP feedback by url/name
    kp_frames = [
        f for f in frames
        if ("kp_feedback" in (f.url or "")) or (f.name and f.name.startswith("kpfb-"))
    ]
    search_order = kp_frames + [f for f in frames if f not in kp_frames]

    roles = ["button", "radio", "option", "menuitemradio", "menuitem", "checkbox"]
    regex = re.compile(r"Оскорбление.*унижение", re.I)

    def _try_in_context(ctx, where: str) -> Optional[Locator]:
        # Try ARIA roles first
        for role in roles:
            cand = ctx.get_by_role(role, name=category_text, exact=False).first
            try:
                cand.wait_for(state="visible", timeout=2500)
                logger.debug("category found in %s via role=%s", where, role)
                return cand
            except PlaywrightTimeoutError:
                pass
        # Try via text → nearest clickable ancestor/label
        try:
            textnode = ctx.get_by_text(regex).first
            textnode.wait_for(state="visible", timeout=2500)
            # climb to clickable
            target = textnode.locator(
                "xpath=ancestor-or-self::*[self::button or @role='button' or @role='radio' or @role='option' or @role='menuitemradio' or @role='menuitem' or @role='checkbox' or self::label][1]"
            ).first
            logger.debug("category found by text in %s → %s", where, locator_info(target))
            return target
        except PlaywrightTimeoutError:
            return None

    # (A) Search inside candidate frames
    for f in search_order:
        target = _try_in_context(f, where=f"frame url={f.url!r}")
        if target is not None:
            human_click(page, target, jitter_times=2, timeout=4000)
            wait_random(page, 300, 700)
            return

    # (B) Shadow DOM on main page using :light() selectors
    # Try to locate any dialog-like container and search within
    try:
        container = page.locator(":light([role='dialog']), :light([aria-modal='true'])").first
        container.wait_for(state="visible", timeout=8000)
        logger.debug("shadow dialog visible: %s", locator_info(container))
        target = _try_in_context(container, where="shadow:dialog")
        if target is not None:
            human_click(page, target, jitter_times=2, timeout=4000)
            wait_random(page, 300, 700)
            return
    except PlaywrightTimeoutError:
        logger.debug("no shadow dialog detected")

    # (C) Broad shadow search without container
    try:
        broad = page.locator(":light(:text-matches('Оскорбление.*унижение', 'i'))").first
        broad.wait_for(state="visible", timeout=5000)
        target = broad.locator(
            "xpath=ancestor-or-self::*[self::button or @role='button' or @role='radio' or @role='option' or @role='menuitemradio' or @role='menuitem' or @role='checkbox' or self::label][1]"
        ).first
        logger.debug("category found via broad :light() search → %s", locator_info(target))
        human_click(page, target, jitter_times=2, timeout=4000)
        wait_random(page, 300, 700)
        return
    except PlaywrightTimeoutError:
        logger.debug("choose_category: category control not found in any context")

    # 1) Пытаемся по старому сценарию (top-level dialog)
    if dialog is not None:
        category_button = None
        try:
            category_button = dialog.get_by_role(
                "button", name=category_text, exact=True
            ).first
            category_button.wait_for(state="visible", timeout=4000)
            logger.debug("category button (exact, top-level) visible: %s", locator_info(category_button))
        except PlaywrightTimeoutError:
            try:
                category_button = dialog.locator(
                    "category-label",
                    has_text=re.compile(r"Оскорбление.*унижение", re.I),
                ).locator("[role='button']").first
                category_button.wait_for(state="visible", timeout=4000)
                logger.debug("category button (regex, top-level) visible: %s", locator_info(category_button))
            except PlaywrightTimeoutError:
                try:
                    category_button = page.locator(
                        "xpath=/html/body/div[5]/div[2]/g-dialog-content/div[2]/div/div/div[5]/div[1]/div/div[2]/div[2]/div[3]/div/category-list/div/category-label[5]/div/div"
                    )
                    category_button.wait_for(state="visible", timeout=4000)
                    logger.debug("category button (xpath, top-level) visible: %s", locator_info(category_button))
                except PlaywrightTimeoutError:
                    category_button = None
        if category_button is not None:
            human_click(page, category_button, jitter_times=2, timeout=4000)
            wait_random(page, 300, 700)
            return

    # 2) Новый сценарий: Google рендерит форму жалобы в iframe (kpfb-stage=2)
    logger.debug("choose_category: falling back to KP feedback iframe flow (url=%s)", page.url)
    iframe_sel = (
        "iframe[src*='kp_feedback'], iframe[name^='kpfb-'], "
        "iframe[title*='feedback'], iframe[title*='Отзыв'], iframe[title*='жалоб']"
    )

    try:
        iframe_loc = page.locator(iframe_sel).first
        iframe_loc.wait_for(state="visible", timeout=8000)
        logger.debug("feedback iframe visible: %s", locator_info(iframe_loc))

        frame = page.frame_locator(iframe_sel).first

        # Пытаемся найти кликабельный контрол по разным aria-ролям
        roles = ["button", "radio", "option", "menuitemradio", "menuitem", "checkbox"]
        target = None
        for role in roles:
            cand = frame.get_by_role(role, name=category_text, exact=False).first
            try:
                cand.wait_for(state="visible", timeout=2500)
                target = cand
                logger.debug("category found inside iframe via role=%s", role)
                break
            except PlaywrightTimeoutError:
                continue

        # Фоллбэк по тексту
        if target is None:
            regex = re.compile(r"Оскорбление.*унижение", re.I)
            try:
                textnode = frame.get_by_text(regex).first
                textnode.wait_for(state="visible", timeout=2500)
                target = textnode.locator(
                    "xpath=ancestor-or-self::*[self::button or @role='button' or @role='radio' or @role='option' or self::label][1]"
                ).first
                logger.debug("category found by text inside iframe: %s", target)
            except PlaywrightTimeoutError:
                target = None

        if target is not None:
            human_click(page, target, jitter_times=2, timeout=4000)
            wait_random(page, 300, 700)
        else:
            logger.debug("choose_category: unable to find category control inside iframe")
    except PlaywrightTimeoutError:
        logger.debug("choose_category: feedback iframe not found; nothing to click")


@log_step
def capture_screenshot(page: Page, path) -> Path:
    from pathlib import Path as _Path
    if isinstance(path, str):
        path = _Path(path)
    path = path.resolve()
    logging.getLogger(LOGGER_NAME).debug("capturing screenshot to: %s", path)
    page.screenshot(path=str(path), full_page=False)
    return path


# ----- New: submit & thank-you handling -----

@log_step
def submit_feedback(page: Page) -> bool:
    """Click the SUBMIT button (Отправить) wherever it is (dialog/iframe/shadow)."""
    logger = logging.getLogger(LOGGER_NAME)

    # (A) Try strict XPath (legacy top-level dialog)
    try:
        loc = page.locator(f"xpath={SUBMIT_XPATH}")
        loc.wait_for(state="visible", timeout=2000)
        logger.debug("submit (xpath) visible: %s", locator_info(loc))
        human_click(page, loc, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        logger.debug("submit not found by xpath, trying frames/shadow")

    # (B) Try in frames
    frames = page.frames
    for f in frames:
        try:
            cand = f.get_by_role("button", name=SUBMIT_TEXT, exact=False).first
            cand.wait_for(state="visible", timeout=1500)
            logger.debug("submit found in frame url=%r by role", f.url)
            human_click(page, cand, jitter_times=1, timeout=4000)
            return True
        except PlaywrightTimeoutError:
            pass
        try:
            cand = f.get_by_text(re.compile(rf"^{SUBMIT_TEXT}$", re.I)).first
            cand.wait_for(state="visible", timeout=1000)
            target = cand.locator(
                "xpath=ancestor-or-self::*[self::button or @role='button' or self::label][1]"
            ).first
            logger.debug("submit found in frame by text → %s", locator_info(target))
            human_click(page, target, jitter_times=1, timeout=4000)
            return True
        except PlaywrightTimeoutError:
            pass

    # (C) Shadow DOM search with :light()
    try:
        target = page.locator(":light(button:has-text('Отправить'))").first
        target.wait_for(state="visible", timeout=2000)
        logger.debug("submit found via :light() role button")
        human_click(page, target, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        pass
    try:
        node = page.locator(":light(:text('Отправить'))").first
        node.wait_for(state="visible", timeout=1500)
        target = node.locator(
            "xpath=ancestor-or-self::*[self::button or @role='button' or self::label][1]"
        ).first
        logger.debug("submit found via :light() text")
        human_click(page, target, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        logger.debug("submit not found in any context")
        return False


@log_step
def wait_for_thank_you(page: Page, timeout_ms: int = 8000) -> bool:
    """Wait until the thank-you message appears after submit."""
    logger = logging.getLogger(LOGGER_NAME)
    regex = re.compile(THANK_YOU_REGEX, re.I)

    t0 = time.perf_counter()

    # (A) Fast path on main page (including shadow)
    try:
        loc = page.get_by_text(regex).first
        loc.wait_for(state="visible", timeout=2000)
        logger.debug("thank-you on main page: %s", locator_info(loc))
        return True
    except PlaywrightTimeoutError:
        pass

    # (B) Check frames repeatedly until timeout
    while (time.perf_counter() - t0) * 1000 < timeout_ms:
        for f in page.frames:
            try:
                loc = f.get_by_text(regex).first
                loc.wait_for(state="visible", timeout=500)
                logger.debug("thank-you in frame url=%r: %s", f.url, shorten(repr(loc), 80))
                return True
            except PlaywrightTimeoutError:
                continue
        page.wait_for_timeout(200)

    logger.debug("thank-you NOT seen within %d ms", timeout_ms)
    return False


@log_step
def close_thank_you(page: Page) -> bool:
    """Click the CLOSE button (Закрыть) after thank-you."""
    logger = logging.getLogger(LOGGER_NAME)

    # (A) Try strict XPath
    try:
        loc = page.locator(f"xpath={CLOSE_XPATH}")
        loc.wait_for(state="visible", timeout=2000)
        logger.debug("close (xpath) visible: %s", locator_info(loc))
        human_click(page, loc, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        logger.debug("close not found by xpath, trying frames/shadow")

    # (B) Frames
    for f in page.frames:
        try:
            cand = f.get_by_role("button", name=CLOSE_TEXT, exact=False).first
            cand.wait_for(state="visible", timeout=1500)
            logger.debug("close found in frame url=%r by role", f.url)
            human_click(page, cand, jitter_times=1, timeout=4000)
            return True
        except PlaywrightTimeoutError:
            pass
        try:
            cand = f.get_by_text(re.compile(rf"^{CLOSE_TEXT}$", re.I)).first
            cand.wait_for(state="visible", timeout=1000)
            target = cand.locator(
                "xpath=ancestor-or-self::*[self::button or @role='button' or self::label][1]"
            ).first
            logger.debug("close found in frame by text → %s", locator_info(target))
            human_click(page, target, jitter_times=1, timeout=4000)
            return True
        except PlaywrightTimeoutError:
            pass

    # (C) Shadow :light()
    try:
        target = page.locator(":light(button:has-text('Закрыть'))").first
        target.wait_for(state="visible", timeout=2000)
        logger.debug("close found via :light() role button")
        human_click(page, target, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        pass
    try:
        node = page.locator(":light(:text('Закрыть'))").first
        node.wait_for(state="visible", timeout=1500)
        target = node.locator(
            "xpath=ancestor-or-self::*[self::button or @role='button' or self::label][1]"
        ).first
        logger.debug("close found via :light() text")
        human_click(page, target, jitter_times=1, timeout=4000)
        return True
    except PlaywrightTimeoutError:
        logger.debug("close not found in any context")
        return False


# ==============================
# Orchestrator
# ==============================

@log_step
def run(query: str, xpath: str, screenshot_path: Path, *, log_level: str = "INFO", enable_trace: bool = False, trace_out: Optional[Path] = None) -> Path:
    """Run the flow: open Google → type query → open complaint → pick target → choose category → screenshot."""
    setup_logging(log_level)
    logger = logging.getLogger(LOGGER_NAME)
    cfg = BrowserConfig(enable_trace=enable_trace, trace_output=(trace_out or BrowserConfig.trace_output))

    logger.info("starting Playwright (headless=%s, trace=%s)", cfg.headless, cfg.enable_trace)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=cfg.headless, args=["--disable-blink-features=AutomationControlled"])
        context = browser.new_context(
            user_agent=cfg.user_agent,
            locale=cfg.locale,
            viewport={"width": cfg.viewport_width, "height": cfg.viewport_height},
            timezone_id=cfg.timezone_id,
            extra_http_headers=cfg.extra_http_headers,
        )

        if cfg.enable_trace:
            logger.info("tracing: start (screenshots, snapshots, sources)")
            context.tracing.start(screenshots=True, snapshots=True, sources=True)

        page = context.new_page()
        attach_debug_listeners(page)

        try:
            open_google(page)
            accept_consent_if_prompted(page)

            search_box = find_search_box(page, xpath)
            logger.debug("search_box: %s", locator_info(search_box))
            focus_search_box_humanly(page, search_box)
            type_query_humanly(page, query)

            wait_for_suggestions(page)
            hover_over_first_suggestion(page)
            screenshot = capture_screenshot(page, "suggestions.png")

            open_complaint_panel(page)
            pick_target_suggestion(page, TARGET_SUGGESTION_TEXT)
            screenshot = capture_screenshot(page, "target.png")
            dialog = wait_for_complaint_dialog(page)
            choose_category(dialog, page, CATEGORY_TEXT)
            screenshot = capture_screenshot(page, "category.png")

            # Submit the feedback
            ok = submit_feedback(page)
            logging.getLogger(LOGGER_NAME).debug("submit_feedback result=%s", ok)
            screenshot = capture_screenshot(page, "submit.png")

            # Wait for thank-you popup, then close it
            seen = wait_for_thank_you(page, timeout_ms=10000)
            logging.getLogger(LOGGER_NAME).debug("thank_you_seen=%s", seen)
            closed = close_thank_you(page)
            logging.getLogger(LOGGER_NAME).debug("close_thank_you result=%s", closed)
            screenshot = capture_screenshot(page, "close.png")
            screenshot = capture_screenshot(page, "submit.png")
            wait_random(page, 400, 900)
            screenshot = capture_screenshot(page, "final.png")
        finally:
            if cfg.enable_trace:
                out = Path(cfg.trace_output).resolve()
                logger.info("tracing: stop → %s", out)
                context.tracing.stop(path=str(out))
            context.close()
            browser.close()
            logger.info("Playwright closed")

    return screenshot


# ==============================
# CLI
# ==============================

@log_step
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Headless Google search with autocomplete screenshot (with detailed debug logging)."
    )
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Поисковый запрос")
    parser.add_argument("--xpath", default=DEFAULT_XPATH, help="Полный XPath поля поиска")
    parser.add_argument("--out", default="screenshot.png", help="Путь к файлу скриншота")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="Уровень логирования")
    parser.add_argument("--trace", action="store_true", help="Включить Playwright Tracing (trace.zip)")
    parser.add_argument("--trace-out", default="trace.zip", help="Путь к trace-архиву")
    args = parser.parse_args()

    screenshot = run(
        args.query,
        args.xpath,
        Path(args.out),
        log_level=args.log_level,
        enable_trace=args.trace,
        trace_out=Path(args.trace_out),
    )
    print(f"Скриншот сохранён: {screenshot}")


if __name__ == "__main__":
    main()
