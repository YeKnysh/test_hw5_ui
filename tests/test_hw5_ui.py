# tests/test_hw5_ui.py
import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager


@pytest.fixture
def driver():
    opts = Options()
    opts.add_argument("--start-maximized")
    drv = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)
    drv.implicitly_wait(2)
    yield drv
    drv.quit()


def close_consent(driver):
    """Закрывает/удаляет баннер согласия (в т.ч. GlobalSQA: 'Соглашаюсь')."""
    end = time.time() + 8
    while time.time() < end:
        # 1) пробуем клик по разным вариантам кнопки
        xps = [
            # GlobalSQA (кнопка с вложенным <p class="fc-button-label">Соглашаюсь</p>)
            "//button[.//p[contains(@class,'fc-button-label')"
            " and contains(translate(normalize-space(.),'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'абвгдеёжзийклмнопрстуфхцчшщъыьэюяabcdefghijklmnopqrstuvwxyz'),'соглашаюсь')]]",
            # Класс consent-кнопки на этом провайдере
            "//button[contains(@class,'fc-cta-consent') or contains(@class,'fc-primary-button')]",
            # Частые тексты на RU/EN
            "//button[contains(translate(.,'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯABCDEFGHIJKLMNOPQRSTUVWXYZ',"
            "'абвгдеёжзийклмнопрстуфхцчшщъыьэюяabcdefghijklmnopqrstuvwxyz'),'принять')]",
            "//button[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'accept')]",
            "//button[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'agree')]",
            "//button[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'allow')]",
        ]
        clicked = False
        for xp in xps:
            for el in driver.find_elements(By.XPATH, xp):
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    driver.execute_script("arguments[0].click();", el)
                    time.sleep(0.2)
                    clicked = True
                    break
                except Exception:
                    continue
            if clicked:
                break

        # 2) если баннер ещё есть — попытаемся удалить оверлей из DOM
        overlay_count = driver.execute_script("""
            const sel = ".fc-consent-root,[class*='consent' i],[class*='cookie' i],[id*='cookie' i]";
            const nodes = [...document.querySelectorAll(sel)];
            const before = nodes.length;
            nodes.forEach(n=>{ try{ n.remove(); }catch(e){} });
            return before;
        """)
        if overlay_count > 0:
            time.sleep(0.2)

        # 3) если уже ничего не перекрывает — выходим
        if not driver.find_elements(By.CSS_SELECTOR, ".fc-consent-root, [class*='consent' i], [class*='cookie' i]"):
            break


# ============================= Задание 1: текст в iframe =============================
def test_text_in_iframe(driver):
    driver.get("https://bonigarcia.dev/selenium-webdriver-java/iframes.html")

    frames = WebDriverWait(driver, 10).until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "iframe"))
    )
    target = "semper posuere integer et senectus justo curabitur."
    target_lower = target.lower()

    found = False
    for fr in frames:
        driver.switch_to.default_content()
        driver.switch_to.frame(fr)
        xp = ("//*[contains(translate(normalize-space(.),"
              "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),"
              f"'{target_lower}')]")
        if driver.find_elements(By.XPATH, xp):
            found = True
            break
    driver.switch_to.default_content()
    assert found, f"Текст не найден ни в одном iframe: '{target}'"


# ============================= Задание 2: Drag & Drop =============================
def test_photo_drag_to_trash(driver):
    driver.get("https://www.globalsqa.com/demo-site/draganddrop/")
    close_consent(driver)

    # Активируем таб Photo Manager (если неактивен)
    try:
        tab = WebDriverWait(driver, 8).until(
            EC.element_to_be_clickable((By.XPATH, "//*[self::li or self::a or self::span][contains(.,'Photo Manager')]"))
        )
        tab.click()
    except Exception:
        pass

    # iframe демо
    frame = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located(
            (By.CSS_SELECTOR, "iframe[src*='photo-manager'], iframe[data-src*='photo-manager']")
        )
    )
    if not (frame.get_attribute("src") or "").strip():
        try:
            tab.click()
        except Exception:
            pass
        WebDriverWait(driver, 10).until(lambda d: (frame.get_attribute("src") or "").strip() != "")

    driver.switch_to.frame(frame)

    # Элементы
    first_photo = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "#gallery > li:not(.placeholder):first-of-type"))
    )
    trash = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#trash")))

    def count_gallery():
        return len(driver.find_elements(By.CSS_SELECTOR, "#gallery > li:not(.placeholder)"))

    def count_trash():
        return len(driver.find_elements(By.CSS_SELECTOR, "#trash li"))

    initial_gallery = count_gallery()
    assert initial_gallery >= 4, f"Ожидали минимум 4 фото в галерее, найдено: {initial_gallery}"

    # Перетаскивание
    ActionChains(driver).drag_and_drop(first_photo, trash).perform()

    WebDriverWait(driver, 10).until(lambda d: count_trash() == 1 and count_gallery() == initial_gallery - 1)
    assert count_trash() == 1, "В корзине должна быть 1 фотография"
    assert count_gallery() == 3, "В галерее должно остаться 3 фотографии"

    driver.switch_to.default_content()
