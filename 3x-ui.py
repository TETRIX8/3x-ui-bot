import argparse
import datetime
import json
import os
import uuid
import requests
import logging
from colorama import init, Fore, Style
from dotenv import load_dotenv  # Для загрузки переменных из .env

# Инициализация colorama
init(autoreset=True)

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("x3_manager.log"),  # Логи записываются в файл
        logging.StreamHandler()  # Логи выводятся в консоль
    ]
)

class X3Manager:
    def __init__(self):
        self.x3 = X3()

    def add_client(self, days, tg_id, user_id):
        try:
            logging.info(f"Добавление клиента: days={days}, tg_id={tg_id}, user_id={user_id}")
            response = self.x3.addClient(days, tg_id, user_id)
            logging.info(f"Клиент успешно добавлен. ID: {user_id}, Ответ сервера: {response}")
            print(Fore.GREEN + f"Клиент успешно добавлен. ID: {user_id}")
            print(Fore.CYAN + f"Ссылка: {self.x3.link(user_id)}")
        except Exception as e:
            logging.error(f"Ошибка при добавлении клиента: {str(e)}")
            print(Fore.RED + f"Ошибка при добавлении клиента: {str(e)}")

    def list_clients(self):
        try:
            logging.info("Запрос списка клиентов...")
            clients = self.x3.list()
            logging.info(f"Получен список клиентов: {clients}")
            print(Fore.YELLOW + "\nСписок клиентов:")
            for client in clients['obj'][0]['settings']['clients']:
                expiry_time = datetime.datetime.utcfromtimestamp(client['expiryTime']/1000).strftime('%Y-%m-%d %H:%M')
                print(Fore.CYAN + f"ID: {client['email']}")
                print(Fore.CYAN + f"UUID: {client['id']}")
                print(Fore.CYAN + f"Истекает: {expiry_time} UTC")
                print(Fore.CYAN + f"Лимит IP: {client['limitIp']}")
                print("-" * 40)
        except Exception as e:
            logging.error(f"Ошибка при получении списка клиентов: {str(e)}")
            print(Fore.RED + f"Ошибка при получении списка: {str(e)}")

    def get_link(self, user_id):
        try:
            logging.info(f"Запрос ссылки для клиента: user_id={user_id}")
            link = self.x3.link(user_id)
            logging.info(f"Получена ссылка для клиента {user_id}: {link}")
            print(Fore.GREEN + f"Ссылка для {user_id}:")
            print(Fore.CYAN + link)
        except Exception as e:
            logging.error(f"Ошибка при получении ссылки для клиента {user_id}: {str(e)}")
            print(Fore.RED + f"Ошибка: {str(e)}")

    def check_status(self, user_id):
        try:
            logging.info(f"Проверка статуса клиента: user_id={user_id}")
            status = self.x3.activ(user_id)
            logging.info(f"Статус клиента {user_id}: {status}")
            print(Fore.GREEN + f"Статус для {user_id}:")
            print(Fore.CYAN + f"Состояние: {status['activ']}")
            print(Fore.CYAN + f"Дата истечения: {status['time']}")
        except Exception as e:
            logging.error(f"Ошибка при проверке статуса клиента {user_id}: {str(e)}")
            print(Fore.RED + f"Ошибка: {str(e)}")

    def update_client(self, days, user_id):
        try:
            logging.info(f"Продление подписки для клиента: days={days}, user_id={user_id}")
            self.x3.updateClient(days, user_id)
            logging.info(f"Подписка для клиента {user_id} продлена на {days} дней")
            print(Fore.GREEN + f"Подписка для {user_id} продлена на {days} дней")
        except Exception as e:
            logging.error(f"Ошибка при продлении подписки для клиента {user_id}: {str(e)}")
            print(Fore.RED + f"Ошибка при обновлении: {str(e)}")


class X3:
    def __init__(self):
        # Загружаем переменные окружения
        self.login = os.getenv('X3_LOGIN')
        self.password = os.getenv('X3_PASSWORD')
        self.host = os.getenv('X3_HOST')

        # Проверяем обязательные параметры
        if not all([self.login, self.password, self.host]):
            missing = []
            if not self.login: missing.append("X3_LOGIN")
            if not self.password: missing.append("X3_PASSWORD")
            if not self.host: missing.append("X3_HOST")
            raise ValueError(Fore.RED + f"Ошибка: Не заданы переменные окружения: {', '.join(missing)}")

        # Проверяем формат URL
        if not self.host.startswith(('http://', 'https://')):
            raise ValueError(Fore.RED + f"Ошибка: Неверный формат X3_HOST. Пример: https://example.com")

        self.ses = requests.Session()
        self._authenticate()

    def _authenticate(self):
        try:
            logging.info("Начало аутентификации...")
            response = self.ses.post(
                f"{self.host}/login",
                json={"username": self.login, "password": self.password}
            )
            response.raise_for_status()
            data = response.json()
            
            # Проверяем успешность аутентификации
            if not data.get("success", False):
                raise ValueError(f"Аутентификация не удалась: {data.get('message', 'Неизвестная ошибка')}")
            
            logging.info(f"Аутентификация успешна. Ответ сервера: {data}")
        except Exception as e:
            logging.error(f"Ошибка аутентификации: {str(e)}")
            raise ConnectionError(f"Ошибка аутентификации: {str(e)}")

    def list(self):
        try:
            logging.info("Отправка запроса на получение списка клиентов...")
            response = self.ses.get(f'{self.host}/panel/api/inbounds/list')
            response.raise_for_status()
            data = response.json()

            # Проверяем успешность операции
            if not data.get("success", False):
                raise ValueError(f"Ошибка получения списка клиентов: {data.get('message', 'Неизвестная ошибка')}")

            # Проверяем структуру данных
            if 'obj' not in data or not isinstance(data['obj'], list):
                raise ValueError("Некорректная структура данных: ключ 'obj' отсутствует или не является списком")
            if 'settings' not in data['obj'][0] or 'clients' not in data['obj'][0]['settings']:
                raise ValueError("Некорректная структура данных: ключ 'settings.clients' отсутствует")

            logging.info(f"Получен ответ от сервера: {data}")
            return data
        except Exception as e:
            logging.error(f"Ошибка при получении списка клиентов: {str(e)}")
            raise

    def addClient(self, days, tg_id, user_id):
        try:
            expiry_time = self._calculate_expiry_time(days)
            client_id = str(uuid.uuid1())
            settings = {
                "clients": [{
                    "id": client_id,
                    "alterId": 90,
                    "email": user_id,
                    "limitIp": 3,
                    "totalGB": 0,
                    "expiryTime": expiry_time,
                    "enable": True,
                    "tgId": tg_id,
                    "subId": ""
                }]
            }
            data = {"id": 1, "settings": json.dumps(settings)}
            logging.info(f"Отправка запроса на добавление клиента: {data}")
            response = self.ses.post(f'{self.host}/panel/api/inbounds/addClient', json=data)
            response.raise_for_status()
            result = response.json()

            # Проверяем успешность операции
            if not result.get("success", False):
                raise ValueError(f"Ошибка добавления клиента: {result.get('message', 'Неизвестная ошибка')}")

            logging.info(f"Клиент успешно добавлен. Ответ сервера: {result}")
            return result
        except Exception as e:
            logging.error(f"Ошибка при добавлении клиента: {str(e)}")
            raise

    def updateClient(self, days, user_id):
        try:
            client_info = self._get_client_info(user_id)
            if not client_info:
                raise ValueError("Клиент не найден")

            expiry_time = self._calculate_expiry_time(days, client_info['expiryTime'])
            settings = {
                "clients": [{
                    "id": client_info['id'],
                    "alterId": 90,
                    "email": user_id,
                    "limitIp": 3,
                    "totalGB": 0,
                    "expiryTime": expiry_time,
                    "enable": True,
                    "tgId": user_id,
                    "subId": ""
                }]
            }
            data = {"id": 1, "settings": json.dumps(settings)}
            logging.info(f"Отправка запроса на обновление клиента: {data}")
            response = self.ses.post(f'{self.host}/panel/api/inbounds/updateClient/{client_info["id"]}', json=data)
            response.raise_for_status()
            result = response.json()

            # Проверяем успешность операции
            if not result.get("success", False):
                raise ValueError(f"Ошибка обновления клиента: {result.get('message', 'Неизвестная ошибка')}")

            logging.info(f"Клиент успешно обновлен. Ответ сервера: {result}")
            return result
        except Exception as e:
            logging.error(f"Ошибка при обновлении клиента: {str(e)}")
            raise

    def link(self, user_id):
        try:
            client_info = self._get_client_info(user_id)
            if not client_info:
                raise ValueError("Клиент не найден")

            stream_settings = self.list()['obj'][0]['streamSettings']
            link = (
                f"vless://{client_info['id']}@vpn-x3.ru:52687/"
                f"?type={stream_settings['network']}"
                f"&security={stream_settings['security']}"
                f"&fp=chrome&pbk=T_95HnSovtH9WNr_XfaJ9iL7xnwp96p8E2A8Q3_t_xk"
                f"&sni=microsoft.com&sid=24705084&spx=%2F#VPN-X3-{user_id}"
            )
            logging.info(f"Сформирована ссылка для клиента {user_id}: {link}")
            return link
        except Exception as e:
            logging.error(f"Ошибка при формировании ссылки для клиента {user_id}: {str(e)}")
            raise

    def activ(self, user_id):
        try:
            client_info = self._get_client_info(user_id)
            if not client_info:
                return {'activ': 'Не зарегистрирован', 'time': '-'}

            now = datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000
            status = {
                'activ': 'Активен' if client_info['enable'] and client_info['expiryTime'] > now else 'Не активен',
                'time': datetime.datetime.utcfromtimestamp(client_info['expiryTime']/1000).strftime('%d-%m-%Y %H:%M') + ' МСК'
            }
            logging.info(f"Статус клиента {user_id}: {status}")
            return status
        except Exception as e:
            logging.error(f"Ошибка при проверке статуса клиента {user_id}: {str(e)}")
            raise

    def _calculate_expiry_time(self, days, current_time=None):
        base_time = datetime.datetime.now(datetime.timezone.utc) if not current_time else datetime.datetime.utcfromtimestamp(current_time/1000)
        return int((base_time + datetime.timedelta(days=days)).timestamp() * 1000)

    def _get_client_info(self, user_id):
        try:
            clients = self.list()['obj'][0]['settings']['clients']
            client_info = next((c for c in clients if c['email'] == user_id), None)
            logging.info(f"Информация о клиенте {user_id}: {client_info}")
            return client_info
        except Exception as e:
            logging.error(f"Ошибка при получении информации о клиенте {user_id}: {str(e)}")
            raise


def display_menu():
    print(Fore.YELLOW + Style.BRIGHT + "Добро пожаловать в X3 Manager!")
    print(Fore.CYAN + "Выберите действие:")
    print(Fore.GREEN + "1. Добавить клиента")
    print(Fore.GREEN + "2. Показать список клиентов")
    print(Fore.GREEN + "3. Получить ссылку для клиента")
    print(Fore.GREEN + "4. Проверить статус клиента")
    print(Fore.GREEN + "5. Продлить подписку клиента")
    print(Fore.RED + "0. Выход")


def main():
    # Загружаем переменные из .env
    load_dotenv()

    manager = X3Manager()

    while True:
        display_menu()
        choice = input(Fore.CYAN + "Введите номер действия: ")

        if choice == "1":
            days = int(input("Введите количество дней подписки: "))
            tg_id = input("Введите Telegram ID клиента: ")
            user_id = input("Введите уникальный ID пользователя: ")
            manager.add_client(days, tg_id, user_id)
        elif choice == "2":
            manager.list_clients()
        elif choice == "3":
            user_id = input("Введите ID пользователя: ")
            manager.get_link(user_id)
        elif choice == "4":
            user_id = input("Введите ID пользователя: ")
            manager.check_status(user_id)
        elif choice == "5":
            days = int(input("Введите количество дней для продления: "))
            user_id = input("Введите ID пользователя: ")
            manager.update_client(days, user_id)
        elif choice == "0":
            print(Fore.YELLOW + "Выход из программы.")
            break
        else:
            print(Fore.RED + "Неверный выбор. Попробуйте снова.")

        input(Fore.CYAN + "\nНажмите Enter, чтобы продолжить...")


if __name__ == "__main__":
    main()
