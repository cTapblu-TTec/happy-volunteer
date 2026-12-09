from datetime import datetime
from pytz import timezone

from database.storage import StorageProtocol


class StButton:
    def __init__(self, name: str = "", clicks: int = 0):
        self.name = name
        self.clicks = clicks


class StUser:
    def __init__(self, name: str = "", rank: str = ""):
        self.name = name
        self.rank = rank
        self.buttons = {}
        self.clicks = 0


async def get_html_file(list_users: list[StUser], list_buttons: list[StButton], file_stat='statistic.html'):
    head = await get_head()

    columns = ['<tr><th>Имя - звание</th>']
    for butt in list_buttons:
        columns.append(f'<th>{butt.name} ({butt.clicks})</th>')
    columns.append('</tr>')

    rows = []
    for user in list_users:
        row = ['<tr>']
        display_name = f"{user.name} - {user.rank}" if user.rank else user.name
        row.append(f'<td>{display_name} ({user.clicks})</td>')

        for butt in list_buttons:
            clicks = user.buttons[butt.name].clicks if butt.name in user.buttons else 0
            row.append(f'<td>{clicks}</td>')

        row.append('</tr>')
        rows.append("".join(row))

    footer = "\n</table>\n</body>\n</html>"
    full_html = head + "".join(columns) + "\n".join(rows) + footer

    with open(file_stat, 'w', encoding='utf-8') as f:
        f.write(full_html)


async def get_sorted_stat(storage: StorageProtocol, stat: list):
    users = {}
    buttons = {}

    for event in stat:
        user = await storage.get_user(pk=event.user_id)
        if not user:
            continue

        if user.name not in users:
            users[user.name] = StUser(name=user.name, rank=user.rank or "")

        st_user = users[user.name]
        st_user.clicks += event.clicks

        if event.button_name not in st_user.buttons:
            st_user.buttons[event.button_name] = StButton(name=event.button_name)
        st_user.buttons[event.button_name].clicks += event.clicks

        if event.button_name not in buttons:
            buttons[event.button_name] = StButton(name=event.button_name)
        buttons[event.button_name].clicks += event.clicks

    list_users = sorted(users.values(), key=lambda x: x.clicks, reverse=True)
    list_buttons = sorted(buttons.values(), key=lambda x: x.clicks, reverse=True)
    return list_users, list_buttons


async def get_head():
    now = datetime.now(timezone('Europe/Moscow')).strftime('%d.%m.%Y %H:%M')

    return f"""<!DOCTYPE HTML>
<html>
<head>
    <meta charset="utf-8">
    <title>Статистика</title>
    <style>
        table {{ border-collapse: collapse; width: 100%; background: #fff; font-family: monospace; }}
        th {{ background: #c71585; color: #fff; font-weight: normal; padding: 5px; }}
        td {{ border: 1px solid #008080; padding: 5px; text-align: center; }}
        body {{ background: #008080; padding: 20px; }}
        caption {{ color: #fff; text-align: left; margin-bottom: 10px; font-weight: bold; }}
    </style>
</head>
<body>
    <table>
    <caption>Отчет от: {now}</caption>
    <colgroup><col style="background:#FFFACD"></colgroup>"""

