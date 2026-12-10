import requests
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PASSES_FILE = BASE_DIR / "passes.txt"


def load_config():
    path = BASE_DIR / ".env"
    if not path.exists():
        raise ValueError("Создайте .env на основе .env.example")
    values = {}
    for number, raw_line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError(f".env:{number}: неверный формат")
        values[key.strip()] = value.strip().strip('"').strip("'")
    required = ("MAIN_COOKIE", "ALT_COOKIES", "GAMEPASS_COST", "GAMEPASS_NAME")
    missing = [key for key in required if not values.get(key)]
    if missing:
        raise ValueError("Заполните в .env: " + ", ".join(missing))
    try:
        cost = int(values["GAMEPASS_COST"])
    except ValueError as error:
        raise ValueError("GAMEPASS_COST должен быть целым числом") from error
    if cost <= 0:
        raise ValueError("GAMEPASS_COST должен быть больше нуля")
    alts = [cookie.strip() for cookie in values["ALT_COOKIES"].split(",") if cookie.strip()]
    if not alts:
        raise ValueError("ALT_COOKIES должен содержать хотя бы один cookie")
    return {
        "main_cookie": values["MAIN_COOKIE"],
        "alts": alts,
        "gamepass_cost": cost,
        "gamepass_name": values["GAMEPASS_NAME"],
        "gamepass_desc": values.get("GAMEPASS_DESCRIPTION", ""),
    }

def get_csrf_and_retry(func):
    def wrapper(*args, **kwargs):
        r = func(*args, **kwargs)
        if r.status_code == 403 and "x-csrf-token" in r.headers:
            csrf = r.headers["x-csrf-token"]
            kwargs["headers"] = {**kwargs.get("headers", {}), "x-csrf-token": csrf}
            r = func(*args, **kwargs)
        return r
    return wrapper

@get_csrf_and_retry
def request(session, method, url, **kwargs):
    kwargs.setdefault("timeout", 15)
    return session.request(method, url, **kwargs)

def get_user_info(cookie_value):
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", cookie_value)
    r = request(s, "GET", "https://users.roblox.com/v1/users/authenticated")
    if r.ok:
        data = r.json()
        return data["id"], data["name"]
    print("Ошибка авторизации:", r.status_code)
    return None, None

def get_robux_balance(cookie_value):
    userid, _ = get_user_info(cookie_value)
    if not userid:
        return None
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", cookie_value)
    r = request(s, "GET", f"https://economy.roblox.com/v1/users/{userid}/currency")
    if r.ok:
        return r.json().get("robux")
    return None

def get_universe_id(cookie_value):
    userid, _ = get_user_info(cookie_value)
    if not userid:
        return None
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", cookie_value)
    r = request(s, "GET", f"https://games.roblox.com/v2/users/{userid}/games?limit=10&sortOrder=Desc")
    if r.ok and r.json()["data"]:
        return r.json()["data"][0]["id"]
    print("Не найдено игр у альта")
    return None

def create_gamepass(cookie_value, universe_id, name, desc, cost):
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", cookie_value)

    r = request(s, "POST", "https://apis.roblox.com/game-passes/v1/game-passes", files={
        "Name": (None, name),
        "Description": (None, desc),
        "UniverseId": (None, str(universe_id)),
    })
    if not r.ok:
        print("Ошибка создания:", r.status_code)
        return None
    gamepass_id = r.json()["gamePassId"]

    r = request(s, "POST", f"https://apis.roblox.com/game-passes/v1/game-passes/{gamepass_id}/details", files={
        "IsForSale": (None, "true"),
        "Price": (None, str(cost)),
    })
    if not r.ok:
        print("Геймпасс создан, но цену выставить не удалось:", r.status_code)
        return None

    link = f"https://www.roblox.com/game-pass/{gamepass_id}/"
    print(f"✅ Создан: {gamepass_id} → {link}")
    return gamepass_id, link

def buy_gamepass(main_cookie, gamepass_id, expected_price):
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", main_cookie)
    r = request(s, "GET", f"https://economy.roblox.com/v1/assets/{gamepass_id}/product-details")
    if not r.ok:
        print("Не удалось получить product details")
        return False
    product = r.json()
    product_id = product["productId"]
    price = product.get("price")
    seller_id = product.get("creatorId") or product.get("sellerId")
    if price != expected_price or not seller_id:
        print("Цена или продавец не совпадают с ожидаемыми данными")
        return False

    headers = {"x-csrf-token": ""}
    data = {
        "expectedCurrency": 1,
        "expectedPrice": price,
        "expectedSellerId": seller_id
    }
    r = request(s, "POST", f"https://economy.roblox.com/v1/purchases/products/{product_id}", json=data, headers=headers)
    if r.ok and r.json().get("purchased"):
        print(f"✅ Куплен геймпасс {gamepass_id}")
        return True
    else:
        print("Ошибка покупки:", r.status_code)
        return False

def main_menu():
    config = load_config()
    main_cookie = config["main_cookie"].removeprefix(".ROBLOSECURITY=")
    cost = config["gamepass_cost"]
    name = config["gamepass_name"]
    desc = config["gamepass_desc"]

    while True:
        print("\n=== Roblox Gamepass Autobot ===")
        print("1. Баланс Robux на main акке")
        print("2. Создать геймпассы на всех альтах")
        print("3. Купить все созданные геймпассы (main)")
        print("4. Выход")
        choice = input("Выбор: ")

        if choice == "1":
            bal = get_robux_balance(main_cookie)
            print(f"Баланс: {bal} Robux" if bal is not None else "Ошибка")

        elif choice == "2":
            created = []
            for index, cookie in enumerate(config["alts"], 1):
                print(f"Обработка аккаунта {index}...")
                cookie = cookie.removeprefix(".ROBLOSECURITY=")
                try:
                    universe = get_universe_id(cookie)
                    if universe:
                        result = create_gamepass(cookie, universe, name, desc, cost)
                        if result:
                            gp_id, _ = result
                            with open(PASSES_FILE, "a", encoding="utf-8") as f:
                                f.write(f"{gp_id}\n")
                            created.append(gp_id)
                except (requests.RequestException, KeyError, ValueError) as error:
                    print(f"Аккаунт {index}: ошибка ({type(error).__name__})")
                time.sleep(5)
            print(f"Создано {len(created)} геймпассов")

        elif choice == "3":
            if not PASSES_FILE.exists():
                print("Сначала создайте геймпассы.")
                continue
            ids = [int(line.strip()) for line in PASSES_FILE.read_text(encoding="utf-8").splitlines() if line.strip().isdigit()]
            if not ids:
                print("Нет геймпассов для покупки.")
                continue
            print(f"Покупка {len(ids)} геймпассов по {cost} Robux каждый.")
            if input("Введите BUY для подтверждения: ").strip() != "BUY":
                print("Покупка отменена.")
                continue
            remaining = []
            for index, gp_id in enumerate(ids):
                try:
                    if not buy_gamepass(main_cookie, gp_id, cost):
                        remaining.append(gp_id)
                except (requests.RequestException, KeyError, ValueError) as error:
                    print(f"Не удалось купить {gp_id}: {type(error).__name__}")
                    remaining.append(gp_id)
                PASSES_FILE.write_text("".join(f"{item}\n" for item in remaining + ids[index + 1:]), encoding="utf-8")
                time.sleep(3)

        elif choice == "4":
            break

if __name__ == "__main__":
    try:
        main_menu()
    except (KeyboardInterrupt, EOFError, ValueError, requests.RequestException) as error:
        print(f"\nВыход: {error}")
