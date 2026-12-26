# Статистика расхода ИИ-агентов

Одна папка на компьютер, для всех проектов сразу. Страница `dashboard.html` показывает, сколько потратили Claude Code и Codex: по дням, проектам, задачам и моделям.

Сами агенты сюда ничего не пишут и токенов на учёт не тратят. Программа `app\collect.py` читает файлы, которые Claude Code и Codex и так ведут о каждой сессии, и записи запусков AgentFlow. Хранятся только числа, даты, названия моделей, проектов и задач. Текстов запросов и ответов здесь нет.

## Поставить

Нужен Python 3.10 или новее. Старые сессии Codex упакованы; их читает Python 3.14 или любой Python с пакетом `zstandard`.

1. Скопируй `app\` и `Обновить.cmd` в папку статистики, например `D:\AI_statistics\`.
2. Дважды щёлкни `Обновить.cmd`. Появится `dashboard.html`.
3. Чтобы страница обновлялась сама после каждой задачи, задай переменную среды пользователя `AGENTFLOW_STATS` с путём этой папки и перезапусти VS Code. Проекты с AgentFlow 3.0.1 и новее добавятся при первом запуске задачи. Добавить проект вручную: `python app\collect.py --project <папка проекта>`.

4. Чтобы ничего не терялось и в проектах без AgentFlow, поставь ежедневный запуск. В PowerShell, из папки статистики:

   ```powershell
   $a = New-ScheduledTaskAction -Execute (Get-Command pythonw).Source -Argument 'app\collect.py' -WorkingDirectory $PWD.Path
   $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
   Register-ScheduledTask 'AI_statistics daily' -Action $a -Trigger (New-ScheduledTaskTrigger -Daily -At 09:00) -Settings $s
   ```

   Окно не появляется. Компьютер был выключен в 9:00 — запуск пройдёт после включения. Убрать: `Unregister-ScheduledTask 'AI_statistics daily'`.

## Обновить

- Само: раз в день (шаг 4) и после каждого запуска исполнителя, если задана `AGENTFLOW_STATS`. Открытая страница подхватит новые данные за полминуты.
- Вручную: `Обновить.cmd`.

Claude Code удаляет файлы сессий примерно через 30 дней. Всё собранное раньше остаётся в `store\`, поэтому обновляй хотя бы раз в две недели.

## Что внутри

| Файл | Что это |
|---|---|
| `dashboard.html`, `version.js` | страница и отметка времени сборки |
| `store\usage-<месяц>.<компьютер>.jsonl` | токены: сессия, день, модель, задача |
| `store\attempts-<месяц>.<компьютер>.jsonl` | запуски исполнителей: модель, вид задачи, итог, причина неудачи |
| `store\projects.<компьютер>.json` | проекты с AgentFlow |
| `app\prices.json` | цены моделей с датой и источником; вышла новая модель — добавь строку |

`store\` — единственная копия старых данных, её не удаляй.
