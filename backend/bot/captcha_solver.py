import os
import json
import time
import requests
from utils.logger import logger

CAPSOLVER_API_URL = "https://api.capsolver.com"


def configure_capsolver_extension(extension_path, api_key):
    """CapSolver Chrome extension'ın config dosyasını API key ile güncelle."""
    config_path = os.path.join(extension_path, "assets", "config.js")

    if not os.path.exists(config_path):
        # Config dosyası yoksa oluştur
        config_dir = os.path.dirname(config_path)
        os.makedirs(config_dir, exist_ok=True)

    config_content = f"""export const defaultConfig = {{
  apiKey: '{api_key}',
  appId: '',
  useCapsolver: true,
  manualSolving: false,
  solvedCallback: 'captchaSolvedCallback',
  solvedFailedCallback: 'captchaSolvedFailedCallback',
  onDetectedCallback: 'onDetectedCallback',
  useProxy: false,
  proxyType: 'http',
  hostOrIp: '',
  port: '',
  proxyLogin: '',
  proxyPassword: '',
  enabledForBlacklistControl: false,
  blackUrlList: [],
  enabledForRecaptcha: true,
  enabledForRecaptchaV3: true,
  enabledForImageToText: true,
  enabledForAwsCaptcha: true,
  enabledForCloudflare: true,
  reCaptchaMode: 'click',
  hCaptchaMode: 'click',
  reCaptchaDelayTime: 0,
  hCaptchaDelayTime: 0,
  textCaptchaDelayTime: 0,
  awsDelayTime: 0,
  reCaptchaRepeatTimes: 10,
  reCaptcha3RepeatTimes: 10,
  hCaptchaRepeatTimes: 10,
  funCaptchaRepeatTimes: 10,
  textCaptchaRepeatTimes: 10,
  awsRepeatTimes: 10,
  reCaptcha3TaskType: 'ReCaptchaV3TaskProxyLess',
  textCaptchaSourceAttribute: 'capsolver-image-to-text-source',
  textCaptchaResultAttribute: 'capsolver-image-to-text-result',
  textCaptchaModule: 'common',
  showSolveButton: true,
}};
"""
    with open(config_path, "w", encoding="utf-8") as f:
        f.write(config_content)

    logger.info("CapSolver extension config güncellendi.")


def solve_captcha_api(api_key, site_key, page_url, captcha_type="HCaptchaTaskProxyLess"):
    """CapSolver API kullanarak CAPTCHA çöz (extension fallback)."""
    logger.info(f"CapSolver API ile CAPTCHA çözülüyor... Tip: {captcha_type}")

    # Task oluştur
    create_payload = {
        "clientKey": api_key,
        "task": {
            "type": captcha_type,
            "websiteURL": page_url,
            "websiteKey": site_key,
        }
    }

    try:
        response = requests.post(
            f"{CAPSOLVER_API_URL}/createTask",
            json=create_payload,
            timeout=30
        )
        result = response.json()

        if result.get("errorId", 1) != 0:
            logger.error(f"CapSolver task oluşturma hatası: {result.get('errorDescription', 'Bilinmeyen hata')}")
            return None

        task_id = result.get("taskId")
        if not task_id:
            logger.error("Task ID alınamadı.")
            return None

        logger.info(f"Task oluşturuldu: {task_id}")

        # Sonucu bekle
        return _wait_for_result(api_key, task_id)

    except Exception as e:
        logger.error(f"CapSolver API hatası: {e}")
        return None


def _wait_for_result(api_key, task_id, max_wait=120, interval=5):
    """CAPTCHA çözüm sonucunu bekle."""
    elapsed = 0
    while elapsed < max_wait:
        try:
            response = requests.post(
                f"{CAPSOLVER_API_URL}/getTaskResult",
                json={"clientKey": api_key, "taskId": task_id},
                timeout=30
            )
            result = response.json()

            status = result.get("status")
            if status == "ready":
                solution = result.get("solution", {})
                token = solution.get("gRecaptchaResponse") or solution.get("token")
                logger.info("CAPTCHA başarıyla çözüldü!")
                return token
            elif status == "failed":
                logger.error(f"CAPTCHA çözüm başarısız: {result.get('errorDescription')}")
                return None

            time.sleep(interval)
            elapsed += interval
            logger.debug(f"CAPTCHA bekleniyor... ({elapsed}s)")

        except Exception as e:
            logger.error(f"Sonuç sorgulama hatası: {e}")
            time.sleep(interval)
            elapsed += interval

    logger.error(f"CAPTCHA çözüm zaman aşımı ({max_wait}s)")
    return None


def inject_captcha_token(driver, token):
    """Çözülen CAPTCHA token'ını sayfaya enjekte et."""
    try:
        # hCaptcha response
        driver.execute_script(f"""
            var hcaptchaResponse = document.querySelector('[name="h-captcha-response"]');
            if (hcaptchaResponse) {{
                hcaptchaResponse.value = "{token}";
            }}
            var gRecaptchaResponse = document.querySelector('[name="g-recaptcha-response"]');
            if (gRecaptchaResponse) {{
                gRecaptchaResponse.value = "{token}";
            }}
        """)
        logger.info("CAPTCHA token enjekte edildi.")
        return True
    except Exception as e:
        logger.error(f"Token enjekte hatası: {e}")
        return False


def detect_captcha_type(driver):
    """Sayfadaki CAPTCHA tipini algıla."""
    try:
        page_source = driver.page_source
        if "h-captcha" in page_source or "hcaptcha" in page_source:
            return "HCaptchaTaskProxyLess"
        elif "g-recaptcha" in page_source or "recaptcha" in page_source:
            return "ReCaptchaV2TaskProxyLess"
        elif "turnstile" in page_source or "cf-turnstile" in page_source:
            return "AntiTurnstileTaskProxyLess"
        return None
    except Exception:
        return None


def get_site_key(driver):
    """Sayfadan CAPTCHA site key'ini çıkar."""
    try:
        # hCaptcha
        site_key = driver.execute_script("""
            var el = document.querySelector('.h-captcha, [data-sitekey]');
            return el ? el.getAttribute('data-sitekey') : null;
        """)
        if site_key:
            return site_key

        # reCAPTCHA
        site_key = driver.execute_script("""
            var el = document.querySelector('.g-recaptcha, [data-sitekey]');
            return el ? el.getAttribute('data-sitekey') : null;
        """)
        return site_key
    except Exception:
        return None
