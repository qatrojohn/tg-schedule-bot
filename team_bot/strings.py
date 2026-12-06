"""Built-in interface text. Each pair is (English, Russian); user-entered content stays literal."""

MESSAGES = {
    "account.admin_denied": (
        "This menu is for the team administrator. Your Telegram ID: {uid}",
        "Меню доступно администратору команды. Ваш Telegram ID: {uid}",
    ),
    "account.connected": (
        "You're connected. Team surveys will appear here.",
        "Вы подключены. Здесь будут появляться опросы команды.",
    ),
    "account.id": (
        "Your Telegram ID: {uid}",
        "Ваш Telegram ID: {uid}",
    ),
    "account.join": (
        "Your Telegram ID: {uid}\nGive this ID to the team administrator so they can add you.",
        "Ваш Telegram ID: {uid}\nПередайте его администратору, чтобы он добавил вас в команду.",
    ),
    "admin.home": (
        "Team schedule\nAdmin menu",
        "Расписание команды\nМеню администратора",
    ),
    "button.add_members": (
        "Add members",
        "Добавить участников",
    ),
    "button.add_role": (
        "Add a role",
        "Добавить должность",
    ),
    "button.add_slots": (
        "Add dates or shifts",
        "Добавить даты или смены",
    ),
    "button.back": (
        "‹ Back",
        "‹ Назад",
    ),
    "button.back_menu": (
        "‹ Main menu",
        "‹ В меню",
    ),
    "button.back_surveys": (
        "‹ My surveys",
        "‹ Мои опросы",
    ),
    "button.cancel": (
        "‹ Cancel",
        "‹ Отмена",
    ),
    "button.cancel_input": (
        "‹ Cancel entry",
        "‹ Отмена ввода",
    ),
    "button.check_default": (
        "Default for new surveys",
        "Правило для новых опросов",
    ),
    "button.check_this": (
        "Check time for this survey",
        "Срок проверки этого опроса",
    ),
    "button.confirm_roles": (
        "Confirm → Dates",
        "Подтвердить → К датам",
    ),
    "button.disable": (
        "Turn off",
        "Отключить",
    ),
    "button.done": (
        "Done",
        "Готово",
    ),
    "button.edit_invitation": (
        "Edit text",
        "Изменить текст",
    ),
    "button.edit_slots": (
        "Edit dates and roles",
        "Изменить даты и должности",
    ),
    "button.invitation": (
        "Invitation text",
        "Текст приглашения",
    ),
    "button.language": (
        "🌐 Language",
        "🌐 Язык",
    ),
    "button.members": (
        "Team members",
        "Участники команды",
    ),
    "button.menu": (
        "Main menu",
        "В меню",
    ),
    "button.next": (
        "Next ›",
        "Далее ›",
    ),
    "button.once": (
        "Once, on a date",
        "Один раз, по дате",
    ),
    "button.prepare": (
        "Prepare a survey",
        "Подготовить опрос",
    ),
    "button.remove_members": (
        "Remove members",
        "Убрать участников",
    ),
    "button.remove_roles": (
        "Remove roles",
        "Убрать должности",
    ),
    "button.remove_selected": (
        "Remove selected ({count})",
        "Убрать выбранные ({count})",
    ),
    "button.remove_slot": (
        "Remove this date / shift",
        "Убрать эту дату / смену",
    ),
    "button.report": (
        "Get Excel again",
        "Получить Excel ещё раз",
    ),
    "button.responses": (
        "Who responded",
        "Кто ответил",
    ),
    "button.resume": (
        "Survey #{pid} · Resume",
        "Опрос №{pid} · продолжить",
    ),
    "button.review": (
        "Next → Send options",
        "Далее → Рассылка",
    ),
    "button.roles": (
        "Team roles",
        "Должности команды",
    ),
    "button.schedule": (
        "Schedule survey",
        "Запланировать рассылку",
    ),
    "button.send_now": (
        "Send now",
        "Разослать сейчас",
    ),
    "button.send_this": (
        "Send time for this survey",
        "Дата и время этой рассылки",
    ),
    "button.survey_roles": (
        "‹ Survey roles",
        "‹ Должности опроса",
    ),
    "button.surveys": (
        "My surveys",
        "Мои опросы",
    ),
    "button.to_draft": (
        "Move back to drafts",
        "Вернуть в черновики",
    ),
    "button.weekly": (
        "Every week",
        "Каждую неделю",
    ),
    "check.prep_note": (
        "You also scheduled a reminder to prepare the next survey for this time.",
        "На это время вы также назначили напоминание о подготовке следующего расписания.",
    ),
    "check.targets": (
        "Response check time\nChoose a survey. At the scheduled time, you will receive a list of names if anyone still needs to respond.",
        "Время проверки ответов\nВыберите опрос. В назначенное время вам придёт именной список, если есть незавершённые ответы.",
    ),
    "check.title": (
        "Response check at {when}",
        "Проверка ответов на {when}",
    ),
    "day.fri": (
        "Fri",
        "Пт",
    ),
    "day.friday": (
        "Friday",
        "Пятница",
    ),
    "day.mon": (
        "Mon",
        "Пн",
    ),
    "day.monday": (
        "Monday",
        "Понедельник",
    ),
    "day.sat": (
        "Sat",
        "Сб",
    ),
    "day.saturday": (
        "Saturday",
        "Суббота",
    ),
    "day.sun": (
        "Sun",
        "Вс",
    ),
    "day.sunday": (
        "Sunday",
        "Воскресенье",
    ),
    "day.thu": (
        "Thu",
        "Чт",
    ),
    "day.thursday": (
        "Thursday",
        "Четверг",
    ),
    "day.tue": (
        "Tue",
        "Вт",
    ),
    "day.tuesday": (
        "Tuesday",
        "Вторник",
    ),
    "day.wed": (
        "Wed",
        "Ср",
    ),
    "day.wednesday": (
        "Wednesday",
        "Среда",
    ),
    "error.action": (
        "Unknown action. Open /polls.",
        "Неизвестное действие. Откройте /polls.",
    ),
    "error.admin_only": (
        "This menu is for the team administrator.",
        "Меню доступно администратору команды.",
    ),
    "error.button": (
        "This button is unavailable. Open /start to continue.",
        "Кнопка недоступна. Откройте /start, чтобы продолжить.",
    ),
    "error.check_order": (
        "Schedule the response check after the survey is sent. Adjust the other time first if needed.",
        "Проверка должна быть позже рассылки. Сначала измените другое время при необходимости.",
    ),
    "error.check_time": (
        "Choose a response check time after the survey is sent.",
        "Время проверки должно быть позже рассылки. Измените срок проверки.",
    ),
    "error.choice_gone": (
        "This option is no longer available.",
        "Этот вариант больше недоступен.",
    ),
    "error.clock_change": (
        "That local time is skipped when clocks change. Choose another time.",
        "Такого местного времени нет из-за перевода часов. Выберите другое время.",
    ),
    "error.confirm_role": (
        "Add a role, then confirm the list.",
        "Добавьте должность, затем подтвердите список.",
    ),
    "error.current_menu": (
        "Open the current menu with /admin.",
        "Откройте актуальное меню через /admin.",
    ),
    "error.date": (
        "Enter a date as YYYY-MM-DD, for example 2026-12-06.",
        "Введите дату в формате ДД.ММ.ГГГГ, например 06.12.2026.",
    ),
    "error.dates_empty": (
        "Send at least one date.",
        "Отправьте хотя бы одну дату.",
    ),
    "error.datetime": (
        "Send the date and time in one message as YYYY-MM-DD HH:MM.",
        "Введите дату и время одним сообщением в формате ДД.ММ.ГГГГ ЧЧ:ММ.",
    ),
    "error.draft_changed": (
        "This survey has already been published. Open it from My surveys.",
        "Этот опрос уже опубликован. Откройте его карточку.",
    ),
    "error.draft_published": (
        "This draft has already been published. Open the survey from /admin.",
        "Черновик уже опубликован. Откройте его карточку через /admin.",
    ),
    "error.first_step": (
        "You are on the first step.",
        "Вы на первом шаге.",
    ),
    "error.invitation_length": (
        "Invitation text must contain between 1 and 1,500 characters.",
        "Текст должен содержать от 1 до 1500 символов.",
    ),
    "error.main_menu": (
        "Open the main menu with /admin.",
        "Откройте главное меню командой /admin.",
    ),
    "error.member": (
        "Send a numeric Telegram ID and a name separated by a space, for example 101 Alex.",
        "Отправьте числовой Telegram ID и имя через пробел. Пример: 101 Анна.",
    ),
    "error.member_empty": (
        "Enter at least one ID and name.",
        "Введите хотя бы один ID и имя.",
    ),
    "error.missing_survey": (
        "Survey not found. Open the survey list again.",
        "Опрос не найден. Откройте список опросов ещё раз.",
    ),
    "error.no_members": (
        "Add team members first.",
        "Сначала добавьте участников в меню команды.",
    ),
    "error.not_open": (
        "This survey is currently unavailable.",
        "Этот опрос сейчас недоступен.",
    ),
    "error.other_survey": (
        "This survey is for a different group of participants.",
        "Этот опрос предназначен для участников другой рассылки.",
    ),
    "error.past": (
        "That time has passed. Choose a future time.",
        "Это время уже прошло. Укажите будущую дату и время.",
    ),
    "error.published": (
        "This survey has already been confirmed. Open it from My surveys.",
        "Опрос уже подтверждён. Откройте его карточку.",
    ),
    "error.role": (
        "Send a role name.",
        "Отправьте название должности.",
    ),
    "error.roles_empty": (
        "Add at least one role to this survey.",
        "Добавьте хотя бы одну должность в этот опрос.",
    ),
    "error.select_one": (
        "Select at least one item first.",
        "Сначала отметьте хотя бы один пункт.",
    ),
    "error.send_started": (
        "The survey has already been sent.",
        "Рассылка уже началась.",
    ),
    "error.send_time": (
        "Choose a future send time or tap Send now.",
        "Выберите будущую дату рассылки или нажмите «Разослать сейчас».",
    ),
    "error.shift_roles": (
        "Select at least one role for each shift or remove the empty shift.",
        "Выберите хотя бы одну должность для каждой смены или уберите пустую смену.",
    ),
    "error.slots_empty": (
        "Add at least one date or shift.",
        "Добавьте хотя бы одну дату или смену.",
    ),
    "error.stage_changed": (
        "This survey has moved to the next stage. Reopen it to see the latest options.",
        "Опрос уже перешёл на следующий этап. Откройте его карточку заново.",
    ),
    "error.stale_menu": (
        "This menu has been updated. Use the latest message or open /admin.",
        "Это меню обновилось. Используйте последнее сообщение или откройте /admin.",
    ),
    "error.stale_survey": (
        "This survey has changed. Open /admin.",
        "Состояние опроса изменилось. Откройте /admin.",
    ),
    "error.start": (
        "Open /start to continue.",
        "Откройте /start, чтобы продолжить.",
    ),
    "error.step_changed": (
        "You have moved to another step. Use the latest message or open /polls.",
        "Вы уже перешли на другой шаг. Продолжите в последнем сообщении или откройте /polls.",
    ),
    "error.submitted": (
        "Your response has already been submitted.",
        "Ваш ответ уже принят.",
    ),
    "error.time": (
        "Enter a time as HH:MM, for example 09:30.",
        "Введите время в формате ЧЧ:ММ, например 09:30.",
    ),
    "excel.absent": (
        "Unable to attend",
        "Не могут участвовать",
    ),
    "excel.all_available": (
        "Everyone who responded can attend at least one date or shift.",
        "Все ответившие могут прийти хотя бы в одну дату или смену.",
    ),
    "excel.assigned": (
        "Final assignment",
        "Кто будет по факту",
    ),
    "excel.available": (
        "Available to attend",
        "Физически могут присутствовать",
    ),
    "excel.filename": (
        "schedule_{date}_{pid}.xlsx",
        "raspisanie_{date}_{pid}.xlsx",
    ),
    "excel.preferred": (
        "Prefer this shift",
        "Желательно быть",
    ),
    "excel.role": (
        "Role",
        "Должность",
    ),
    "excel.sheet": (
        "Schedule",
        "Расписание",
    ),
    "excel.title": (
        "Team schedule · survey {pid}",
        "Расписание команды · опрос {pid}",
    ),
    "help.admin": (
        "\n/admin — open the admin menu",
        "\n/admin — меню администратора",
    ),
    "help.commands": (
        "/start — connect to the bot\n/id — see your Telegram ID\n/polls — resume a survey",
        "/start — подключиться\n/id — узнать свой ID\n/polls — продолжить опрос",
    ),
    "help.fallback": (
        "Open /polls to resume a survey or /start to connect.",
        "Откройте /polls, чтобы продолжить опрос, или /start для подключения.",
    ),
    "history.empty": (
        "No surveys yet.",
        "Опросов пока нет.",
    ),
    "inbox.empty": (
        "You have no unfinished surveys.",
        "Сейчас у вас нет незавершённых опросов.",
    ),
    "inbox.open": (
        "Your open surveys",
        "Ваши открытые опросы",
    ),
    "input.invitation": (
        "Send your English invitation as one message (up to 1,500 characters).",
        "Отправьте текст приглашения на русском одним сообщением (до 1500 символов).",
    ),
    "input.local_datetime": (
        "{title}. Send the date and local time in one message.\n\n{example} 09:00\n\nTime zone: {zone}.",
        "{title}. Введите дату и местное время одним сообщением.\n\n{example} 09:00\n\nЧасовой пояс: {zone}.",
    ),
    "input.members": (
        "Send each person's numeric Telegram ID and name, separated by a space. Enter one person per line. Sending an existing ID updates the name.\n\n<user ID> Alex\n<user ID> Sam\n\nMembers can find their ID by sending /id in a private chat with the bot.",
        "Отправьте числовой Telegram ID и имя через пробел. Можно добавить сразу несколько человек, по одному на строку. Повторный ввод ID обновит имя.\n\n<ID участника> Анна\n<ID участника> Иван\n\nУчастник может узнать свой ID командой /id в личном чате с ботом.",
    ),
    "input.roles": (
        "Send a role name. To add several roles, enter one per line.",
        "Отправьте название должности. Несколько должностей можно ввести по одной на строку.",
    ),
    "input.slots": (
        "Enter a date. For multiple shifts on one day, add a name after the vertical bar. Enter one shift per line.\n\n{example} | Morning\n{example} | Evening\n\nFor a whole day, just enter {example}.",
        "Введите дату. Если в этот день несколько смен, допишите название после знака |. Можно отправить несколько строк сразу.\n\n{example} | Утро\n{example} | Вечер\n\nДля целого дня достаточно даты: {example}",
    ),
    "input.weekly": (
        "Enter the local time as HH:MM, for example 09:00.\nTime zone: {zone}.",
        "Введите местное время в формате ЧЧ:ММ. Например, 09:00.\nЧасовой пояс: {zone}.",
    ),
    "invitation.default": (
        "Hello! Please help us plan the team schedule. Select the roles you can fill and the dates or shifts you can attend.",
        "Добрый день! Помогите составить расписание команды. Отметьте, какие позиции вы можете занимать и когда сможете прийти.",
    ),
    "invitation.heading": (
        "Invitation in English\n\n",
        "Приглашение на русском\n\n",
    ),
    "label.member": (
        "Member name must contain between 1 and {limit} printable characters.",
        "Имя участника должно содержать от 1 до {limit} печатных символов.",
    ),
    "label.role": (
        "Role name must contain between 1 and {limit} printable characters.",
        "Название должности должно содержать от 1 до {limit} печатных символов.",
    ),
    "label.shift": (
        "Shift name must contain between 1 and {limit} printable characters.",
        "Название смены должно содержать от 1 до {limit} печатных символов.",
    ),
    "language.choose": (
        "Choose a language for the whole team. This setting also applies to Excel reports.",
        "Выберите язык для всей команды. Он также применяется к отчётам Excel.",
    ),
    "launch.empty": (
        "Survey #{pid} was moved back to drafts because the team has no members.",
        "Опрос №{pid} вернулся в черновики. В списке команды не осталось участников.",
    ),
    "launch.started": (
        "Survey #{pid} is open. Connected members: {connected} of {total}.",
        "Рассылка опроса №{pid} началась. Подключённых участников: {connected} из {total}.",
    ),
    "launch.waiting": (
        "\nThese members have yet to open a private chat with the bot. Ask them to tap Start.",
        "\nЕщё не открыли личный чат с ботом. Попросите их нажать «Старт».",
    ),
    "list.empty": (
        "The list is empty.",
        "Список пока пуст.",
    ),
    "log.check": (
        "Survey #%s: response summary queued for the administrator.",
        "Опрос №%s: назначенная проверка, сводка поставлена в очередь администратору.",
    ),
    "log.launch": (
        "Survey #%s opened for %s team members.",
        "Опрос №%s: начата рассылка, в списке %s участников.",
    ),
    "log.report": (
        "Survey #%s: all responses received, Excel report queued.",
        "Опрос №%s: получены все ответы, Excel поставлен в очередь.",
    ),
    "log.telegram_retry": (
        "Telegram temporarily unavailable (code %s), retry in %s s",
        "Telegram временно недоступен (код %s), повтор через %s с",
    ),
    "log.telegram_rejection": (
        "Telegram rejected delivery (%s, code %s)",
        "Telegram отклонил доставку (%s, код %s)",
    ),
    "members.list": (
        "Team members · {count}\n● connected   ○ waiting for /start\n\n{body}",
        "Участники команды · {count}\n● подключён   ○ ожидает /start\n\n{body}",
    ),
    "notice.undelivered": (
        "Survey #{pid}: Telegram could not deliver the invitation to {name}. Ask them to open the bot and tap Start.",
        "Опрос №{pid}. Telegram не доставил приглашение: {name}. Попросите участника открыть чат с ботом и нажать /start.",
    ),
    "prep.message": (
        "It's time to prepare the team schedule. Open your surveys to get started.",
        "Пора подготовить расписание команды. Откройте список своих опросов.",
    ),
    "question.available": (
        "2 of 3 · Which dates or shifts can you attend?\nIf you cannot attend any, leave everything unchecked and tap Next.",
        "2 из 3 · В какие даты или смены вы физически можете прийти?\nЕсли ни в одну, оставьте все пункты пустыми и нажмите «Далее».",
    ),
    "question.preferred": (
        "3 of 3 · Which of these dates or shifts would you prefer?\nIf you have no preference, just tap Next.",
        "3 из 3 · В какие из этих дат или смен вам предпочтительно прийти?\nЕсли предпочтений нет, просто нажмите «Далее».",
    ),
    "question.roles": (
        "1 of 3 · Which roles can you fill?",
        "1 из 3 · Какие должности вы умеете занимать?",
    ),
    "remove.members": (
        "team members",
        "участников",
    ),
    "remove.prompt": (
        "Remove {source}\nSelect the items and confirm.",
        "Убрать {source}\nОтметьте пункты и подтвердите выбор.",
    ),
    "remove.roles": (
        "team roles",
        "должности команды",
    ),
    "remove.survey_roles": (
        "survey roles",
        "должности опроса",
    ),
    "report.caption": (
        "Survey #{pid} is complete. Responses received: {count}. Enter the final assignments in the last Excel column.",
        "Опрос №{pid} завершён. Получено ответов: {count}. Заполните последний столбец в Excel.",
    ),
    "report.missed": (
        "\nUndelivered invitations: {count}. Open the survey and select Who responded to see the names.",
        "\nНе получили приглашение: {count}. Имена — в карточке опроса, кнопка «Кто ответил».",
    ),
    "review.check": (
        "Response check for admin: {when}",
        "Проверка ответов для администратора: {when}",
    ),
    "review.check_now": (
        "If sent now, responses will be checked at {when}.",
        "При отправке прямо сейчас проверка: {when}.",
    ),
    "review.checked": (
        "Response check complete. The survey is still open.",
        "Проверка выполнена. Сбор ответов продолжается.",
    ),
    "review.more_slots": (
        "Additional shifts: {count}.",
        "Ещё смен: {count}.",
    ),
    "review.responses": (
        "\nResponses completed: {done} of {total}.",
        "\nЗавершили опрос: {done} из {total}.",
    ),
    "review.send": (
        "Send to members: {when}",
        "Рассылка участникам: {when}",
    ),
    "review.slot_count": (
        "Dates / shifts: {count}",
        "Дат / смен: {count}",
    ),
    "review.slot_roles": (
        "• {slot} · roles: {count}",
        "• {slot} · должностей: {count}",
    ),
    "review.team": (
        "\nTeam members: {total}. Connected: {connected}.",
        "\nУчастников: {total}. Подключились: {connected}.",
    ),
    "review.zone": (
        "Time zone: {zone}",
        "Часовой пояс: {zone}",
    ),
    "roles.confirm": (
        "Survey #{pid} · Use these roles?",
        "Опрос №{pid} · использовать эти должности?",
    ),
    "roles.default": (
        "Default team roles",
        "Постоянный список должностей",
    ),
    "runtime.conflict": (
        "Telegram detected another process using this token or an active webhook.",
        "Telegram обнаружил другой процесс с тем же токеном или включённый webhook.",
    ),
    "runtime.identity": (
        "Telegram could not confirm the bot's identity.",
        "Telegram не подтвердил личность бота.",
    ),
    "runtime.locked": (
        "A bot instance is already using this database.",
        "С этой базой уже запущен один экземпляр бота.",
    ),
    "runtime.offline": (
        "No response from Telegram (code %s). Retrying in %s s.",
        "Нет ответа Telegram (код %s). Повтор через %s с.",
    ),
    "runtime.owner": (
        "ADMIN_ID must belong to a person. Use /id to find it.",
        "ADMIN_ID должен принадлежать человеку. Узнайте ID через /id.",
    ),
    "runtime.started": (
        "Bot started. Version %s. Time zone: %s.",
        "Бот запущен. Версия %s. Часовой пояс: %s.",
    ),
    "runtime.token": (
        "Telegram rejected the token. Check BOT_TOKEN in .env.",
        "Telegram отклонил токен. Проверьте BOT_TOKEN в .env.",
    ),
    "runtime.webhook": (
        "This bot has an active webhook. Use a separate token from @BotFather or disconnect the previous integration before switching.",
        "На этом боте включён webhook. Используйте отдельный токен от BotFather или отключите прежнее подключение перед переносом.",
    ),
    "setup.apply": (
        "Apply the settings with: docker compose up -d --build --force-recreate bot",
        "Для применения выполните: docker compose up -d --build --force-recreate bot",
    ),
    "setup.bad_owner": (
        "Set ADMIN_ID in .env to your positive numeric Telegram user ID.",
        "Укажите в .env свой положительный числовой Telegram ID в поле ADMIN_ID.",
    ),
    "setup.bad_reply": (
        "Telegram returned unexpected information while verifying the token.",
        "Telegram вернул неожиданные данные при проверке токена.",
    ),
    "setup.bad_token": (
        "Set BOT_TOKEN in .env to the full token from @BotFather.",
        "Укажите в .env полный токен от @BotFather в поле BOT_TOKEN.",
    ),
    "setup.bad_zone": (
        "Enter an IANA time zone, for example UTC or Europe/Berlin.",
        "Укажите часовой пояс из базы IANA, например UTC или Europe/Berlin.",
    ),
    "setup.bot_number": (
        "with ID {number}",
        "с ID {number}",
    ),
    "setup.changed": (
        "The configuration file changed during setup. Run setup again.",
        "Файл настроек изменился за время ввода. Запустите настройку ещё раз.",
    ),
    "setup.interrupted": (
        "Input cancelled. Previous settings were kept.",
        "Ввод прерван. Прежние настройки сохранены.",
    ),
    "setup.network": (
        "Could not verify the token. Check the server connection to api.telegram.org.",
        "Не удалось проверить токен. Проверьте соединение сервера с api.telegram.org.",
    ),
    "setup.owner": (
        "Administrator's Telegram ID [{default}]: ",
        "Telegram ID администратора [{default}]: ",
    ),
    "setup.owner_is_bot": (
        "Enter a person's Telegram ID. The ID you entered belongs to the bot.",
        "Введите ID человека. Сейчас указан ID самого бота.",
    ),
    "setup.rejected": (
        "Telegram rejected the token. Copy the current token from @BotFather.",
        "Telegram отклонил токен. Скопируйте актуальный токен из @BotFather.",
    ),
    "setup.saved": (
        "Settings saved. ADMIN_ID={owner}, BOT_TZ={zone}.",
        "Настройки сохранены. ADMIN_ID={owner}, BOT_TZ={zone}.",
    ),
    "setup.terminal": (
        "Open a terminal or SSH session and run setup there.",
        "Откройте терминал или SSH-сессию и запустите настройку в ней.",
    ),
    "setup.token": (
        "Token from @BotFather: ",
        "Токен от @BotFather: ",
    ),
    "setup.token_change": (
        "New token from @BotFather (Enter to keep the current token): ",
        "Новый токен от @BotFather (Enter — оставить текущий): ",
    ),
    "setup.try_later": (
        "Telegram could not verify the token. Try again later.",
        "Telegram сейчас не подтвердил токен. Повторите настройку позже.",
    ),
    "setup.verified": (
        "Telegram verified the bot {label}.",
        "Telegram подтвердил бота {label}.",
    ),
    "setup.zone": (
        "Team time zone [{default}]: ",
        "Часовой пояс команды [{default}]: ",
    ),
    "slot.pick_roles": (
        "\nSelect the roles you need.",
        "\nОтметьте нужные должности.",
    ),
    "slots.intro": (
        "Survey #{pid} · Dates and shifts\nNew shifts include all survey roles. Select a shift to change which roles it needs.",
        "Опрос №{pid} · даты и смены\nВ новой смене отмечены все должности опроса. Нажмите на смену, чтобы изменить её список.",
    ),
    "status.blocked": (
        "{name} — invitation not delivered",
        "{name} — приглашение не доставлено",
    ),
    "status.complete": (
        "complete",
        "завершён",
    ),
    "status.done": (
        "Responded",
        "Прошли опрос",
    ),
    "status.draft": (
        "draft",
        "черновик",
    ),
    "status.heading": (
        "{title} · survey #{pid}",
        "{title} · опрос №{pid}",
    ),
    "status.open": (
        "collecting responses",
        "идёт сбор",
    ),
    "status.pending": (
        "No response yet",
        "Не прошли опрос",
    ),
    "status.scheduled": (
        "scheduled",
        "запланирован",
    ),
    "status.team": (
        "Team responses",
        "Ответы команды",
    ),
    "status.waiting": (
        "{name} — waiting for /start",
        "{name} — ожидает /start",
    ),
    "survey.question": (
        "Survey #{pid}\n{question}",
        "Опрос №{pid}\n{question}",
    ),
    "survey.short_status": (
        "#{pid} · {status}",
        "№{pid} · {status}",
    ),
    "survey.status": (
        "Survey #{pid} · {status}",
        "Опрос №{pid} · {status}",
    ),
    "survey.thanks": (
        "Thank you! Your responses have been saved for the team schedule.",
        "Спасибо! Ответы приняты и будут учтены при составлении расписания.",
    ),
    "timing.check": (
        "Response check time",
        "Время проверки",
    ),
    "timing.check_hint": (
        "\nThis default applies to new surveys. To change an existing survey, select its number.",
        "\nЭто правило для новых опросов. Срок текущего опроса можно задать по его номеру.",
    ),
    "timing.check_this": (
        "Response check for survey #{pid}",
        "Срок проверки ответов по опросу №{pid}",
    ),
    "timing.details": (
        "{title}\n{rule}\nTime zone: {zone}.",
        "{title}\n{rule}\nЧасовой пояс: {zone}.",
    ),
    "timing.once_suffix": (
        " · once",
        " · однократно",
    ),
    "timing.prep": (
        "Preparation reminder",
        "Напомнить о подготовке",
    ),
    "timing.send": (
        "Survey send time",
        "Время рассылки",
    ),
    "timing.send_hint": (
        "\nThis is the default for new surveys. Open an individual survey to change its send time.",
        "\nНастройка по умолчанию для новых рассылок. Время конкретного опроса меняется в его карточке.",
    ),
    "timing.send_this": (
        "Send date and time",
        "Дата и время рассылки",
    ),
    "timing.unset": (
        "not set",
        "не задано",
    ),
    "timing.weekly": (
        "{day}, {time} · every week",
        "{day}, {time} · еженедельно",
    ),
    "weekday.choose": (
        "{title} · Choose a day of the week.",
        "{title} · выберите день недели.",
    ),
}
