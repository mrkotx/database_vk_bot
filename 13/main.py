from PERSONAL_DATA import API_KEY, GROUP_ID
from data import db_sessions
from data.user import User
from data.task import Task

import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from vk_api.utils import get_random_id
from sqlalchemy import select, func

vk_session = vk_api.VkApi(token=API_KEY)
vk = vk_session.get_api()
longpoll = VkBotLongPoll(vk_session, GROUP_ID)


def get_main_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('Начать', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('Задачи', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('Статистика', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('Отмена', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('Помощь', color=VkKeyboardColor.SECONDARY)
    keyboard.add_line()
    keyboard.add_button('Выход', color=VkKeyboardColor.NEGATIVE)
    return keyboard


def send_message(peer_id, text, keyboard=None):
    params = {'peer_id': peer_id, 'message': text, 'random_id': get_random_id()}
    if keyboard is not None:
        params['keyboard'] = keyboard if isinstance(keyboard, str) else keyboard.get_keyboard()
    vk.messages.send(**params)


def process_message(user_id, peer_id, text):
    parts = text.strip().split(maxsplit=1)
    if not parts:
        return

    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ''

    with db_sessions.create_session() as session:
        try:
            user = session.scalars(select(User).where(User.vk_id == user_id)).first()
            if not user:
                user = User(vk_id=user_id)
                session.add(user)
                session.commit()

            # Команда отмена (сбрасывает состояние)
            if cmd == 'отмена':
                user.state = None
                session.commit()
                send_message(peer_id, 'Действие отменено.', keyboard=get_main_keyboard())
                return

            # Если бот ждёт текст задачи после нажатия кнопки «Добавить»
            if user.state == 'waiting_task':
                task = Task(user_id=user.id, text=text.strip())
                user.state = None
                session.add(task)
                session.commit()
                send_message(peer_id, f'Задача №{task.id} добавлена.', keyboard=get_main_keyboard())
                return

            if cmd in ('старт', 'начать'):
                send_message(peer_id, 'Привет! Я бот для хранения задач. Напиши «помощь».', keyboard=get_main_keyboard())

            elif cmd == 'помощь':
                help_text = (
                    'Команды:\n'
                    '• добавить <текст> (или кнопка «Добавить»)\n'
                    '• задачи\n'
                    '• выполнить <номер>\n'
                    '• удалить <номер>\n'
                    '• статистика\n'
                    '• отмена'
                )
                send_message(peer_id, help_text, keyboard=get_main_keyboard())

            elif cmd == 'добавить':
                if not arg:
                    user.state = 'waiting_task'
                    session.commit()
                    send_message(peer_id, 'Введите текст задачи следующим сообщением (или нажмите «Отмена»):', keyboard=get_main_keyboard())
                    return
                task = Task(user_id=user.id, text=arg)
                session.add(task)
                session.commit()
                send_message(peer_id, f'Задача №{task.id} добавлена.', keyboard=get_main_keyboard())

            elif cmd == 'задачи':
                tasks = session.scalars(select(Task).where(Task.user_id == user.id).order_by(Task.id)).all()
                if not tasks:
                    send_message(peer_id, 'Задач нет.', keyboard=get_main_keyboard())
                    return
                lines = [f"{t.id}. {'[x]' if t.is_done else '[ ]'} {t.text}" for t in tasks]
                send_message(peer_id, '\n'.join(lines), keyboard=get_main_keyboard())

            elif cmd == 'выполнить':
                if not arg.isdigit():
                    send_message(peer_id, 'Задача не найдена либо номер некорректен. Пример: выполнить 1', keyboard=get_main_keyboard())
                    return
                task = session.scalars(select(Task).where(Task.id == int(arg), Task.user_id == user.id)).first()
                if not task:
                    send_message(peer_id, 'Задача не найдена либо номер некорректен.', keyboard=get_main_keyboard())
                    return
                task.is_done = True
                session.commit()
                send_message(peer_id, f'Задача №{task.id} выполнена.', keyboard=get_main_keyboard())

            elif cmd == 'удалить':
                if not arg.isdigit():
                    send_message(peer_id, 'Задача не найдена либо номер некорректен. Пример: удалить 1', keyboard=get_main_keyboard())
                    return
                task = session.scalars(select(Task).where(Task.id == int(arg), Task.user_id == user.id)).first()
                if not task:
                    send_message(peer_id, 'Задача не найдена либо номер некорректен.', keyboard=get_main_keyboard())
                    return
                session.delete(task)
                session.commit()
                send_message(peer_id, f'Задача №{arg} удалена.', keyboard=get_main_keyboard())

            elif cmd == 'статистика':
                total = session.scalar(select(func.count(Task.id)).where(Task.user_id == user.id))
                done = session.scalar(select(func.count(Task.id)).where(Task.user_id == user.id, Task.is_done == True))
                send_message(
                    peer_id,
                    f'Всего задач: {total}\nВыполнено: {done}\nНе выполнено: {total - done}',
                    keyboard=get_main_keyboard()
                )

            elif cmd == 'выход':
                send_message(peer_id, 'Клавиатура скрыта. Напишите «Начать», чтобы вернуть.', keyboard=VkKeyboard.get_empty_keyboard())

            else:
                send_message(peer_id, 'Неизвестная команда. Напиши «помощь».', keyboard=get_main_keyboard())

        except Exception as e:
            session.rollback()
            print(f'Ошибка БД: {e}')
            send_message(peer_id, 'Произошла ошибка. Попробуйте ещё раз.', keyboard=get_main_keyboard())


def main():
    print('Бот запущен')
    for event in longpoll.listen():
        if event.type == VkBotEventType.MESSAGE_NEW:
            msg = event.object.message
            if msg['peer_id'] != msg['from_id']:
                send_message(msg['peer_id'], 'Напишите мне в личные сообщения.')
                continue
            process_message(msg['from_id'], msg['peer_id'], msg.get('text', ''))


if __name__ == '__main__':
    main()
