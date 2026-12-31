# Навык КП REDKEDS

Навык для Claude, который готовит коммерческие предложения и сметы в форме агентства REDKEDS. На входе бриф, письмо, ТЗ тендера или запись встречи. На выходе текст КП, готовый к импорту в Google Docs, и почасовая смета в Excel с формулами.

## Что внутри

```
skills/redkeds-kp/
├── SKILL.md                порядок работы над КП
├── references/
│   ├── agency.md           описание REDKEDS: услуги, рынки, позиционирование
│   ├── structure.md        разделы КП и тон
│   ├── services.md         типовые этапы, сроки, результаты, исключения
│   ├── estimate.md         правила сметы, НДС, условия
│   └── cases.md            кейсы с ссылками
├── assets/                 шаблон КП и логотип
├── examples/               вымышленный пример: КП и смета
├── scripts/
│   ├── build_estimate.py   собирает смету xlsx
│   ├── check_kp.py         проверяет разделы, суммы и сверяет КП со сметой
│   └── kp_to_html.py       готовит КП к импорту в Google Docs
└── local/                  ваши ставки и ссылки, в git не попадают
```

## Установка

**Claude Code.** 

```bash
claude plugin marketplace add kaisenobel/redkeds-kp-skill
claude plugin install redkeds-kp@redkeds
```

**Без плагина.** Скопируйте папку `skills/redkeds-kp` в `~/.claude/skills/`.

**Приложение Claude.** Заархивируйте папку `skills/redkeds-kp` в ZIP и загрузите в настройках, раздел с навыками.

Скриптам нужны Python 3.9+ и `pip install -r requirements.txt`.

## Настройка

Ставки, ориентиры цен, контакты и ссылки на базу КП хранятся отдельно от репозитория:

```bash
mkdir -p ~/.redkeds-kp
cp skills/redkeds-kp/local/settings.example.json ~/.redkeds-kp/settings.json
```

Заполните файл своими данными. В примере все ставки равны 1000 ₽, это заглушка.

## Как пользоваться

Опишите задачу обычными словами:

> Сделай КП по этому брифу, бюджет до 3 млн, отправить нужно в пятницу.

> Посчитай смету на ребрендинг сети кофеен, 40 носителей.

> Проверь это КП перед отправкой.

Навык не отправляет КП клиенту. Перед отправкой его проверяет менеджер.

## Проверка после изменений

```bash
cd skills/redkeds-kp
python scripts/check_kp.py examples/kp.md --estimate examples/estimate.json --settings local/settings.example.json
```

Должно получиться «Ошибок: 0, предупреждений: 0».

## Что не публиковать

Не добавляйте в репозиторий ставки, сметы, тексты КП реальных клиентов, личные телефоны и ссылки на внутренние папки. `.gitignore` закрывает `local/`, `.xlsx` и `.html`, но не тексты в `.md`.
