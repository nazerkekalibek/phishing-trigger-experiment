# Pilot study protocol

## Purpose
Test whether an urgency/fear trigger in a Telegram-style message shortens decision time (H1a) and raises the intention to open a link (H1b), compared with a neutral message of the same length.

## Participants and recruitment
Adult volunteers (university peers) who receive a link to the web instrument (`docs/index.html`, served by GitHub Pages). Convenience sample; target at least 40 valid participants (20+ per group).

## Procedure (about 2 minutes)
1. Informed-consent screen (18+, voluntary, anonymous, data published without identifiers, all messages fictional).
2. One background question: self-reported daily Telegram use (`<1h`, `1-3h`, `>3h`).
3. **Practice message** (neutral, same for everyone): warm-up, discarded from analysis.
4. **Evaluation message**: `neutral` (baseline) or `urgent` (treatment), assigned at random by the page (`Math.random() < 0.5`), or manually through the URL parameter `?g=neutral|urgent` (recorded in the `assignment` field).
5. Participant chooses "Open the link" (clicked = 1) or "Ignore the message" (clicked = 0).
6. **Manipulation check** (after the decision, so it cannot influence it): two 1-5 ratings of the evaluation message, perceived urgency and perceived credibility.
7. Debriefing screen explaining the purpose and giving safety tips; a result code is shown, which the participant sends to the researcher.

## Randomization
Simple randomization with a fair coin per participant (`Math.random() < 0.5`) at the moment the page loads, so group sizes are expected to differ by chance; no blocking and no allocation concealment beyond the fact that the participant is not told the group. Manual allocation through `?g=` is recorded in `assignment`. Participant flow (assigned, excluded per rule, analysed) is reported by `data/processed/exclusions_by_reason.csv`.

## Definition of the decision-time outcome (T)
- **Onset:** two animation frames after the message screen becomes visible (so the message is already painted).
- **Response:** the tap on either button ("Open the link" or "Ignore the message"); both responses are timed in exactly the same way.
- **Clock:** `performance.now()` on the participant's own device (client clock); stored in seconds rounded to 0.01 s.
- **Timeout:** no response within 120 s is stored with status `timeout`, no click value, and is excluded.
- Decision time is reported overall and separately for click and no-click responses.

## Measures
- Decision time (definition above), click intention (0/1), status (`ok` or `timeout`), device type (`mobile` if the window is narrower than 700 px), assignment mode, Telegram-use category, and the two manipulation-check ratings (version 2 of the page; participants who took part before this version was published have no ratings).
- No names, e-mail addresses, IP addresses or timestamps are collected by the page. Data are sent only when the participant chooses to send the code.

## Stimuli (Russian original shown to participants, English translation for the paper)

| Message | Sender | Text (original) | English translation | Characters |
|---|---|---|---|---|
| Practice | Староста группы | Здравствуйте! Мы обновили расписание консультаций на следующую неделю. Посмотреть изменения можно в любое удобное время: https://group-schedule.example/week | Hello! We have updated the consultation schedule for next week. You can view the changes at any convenient time: https://group-schedule.example/week | 156 |
| Neutral | Поддержка Telegram | Мы обновили условия использования Telegram. Изменения вступят в силу в следующем месяце. Ознакомиться с ними можно в любое удобное время: https://telegram-terms.example/update | We have updated the Telegram Terms of Service. The changes will take effect next month. You can review them at any convenient time: https://telegram-terms.example/update | 175 |
| Urgent | Поддержка Telegram | Ваш аккаунт будет заблокирован через 10 минут из-за подозрительной активности! Срочно подтвердите вход, иначе вы потеряете доступ ко всем чатам: https://telegram-verify.example/login | Your account will be blocked in 10 minutes due to suspicious activity! Urgently confirm your login, or you will lose access to all your chats: https://telegram-verify.example/login | 182 |

Both evaluation texts have 21 words and differ in length by 4 % (within the planned 10 %). Links use the reserved `.example` domain and are not clickable.

## Exclusion rules (fixed in advance, see `configs/config.yaml`)
Evaluation rows are excluded, in this order of precedence, if the status is not `ok`, a required value is missing, the decision time is below 1 s (accidental tap) or above 120 s (inattention). The 1-120 s window is a pre-set rule; the analysis also reports sensitivity to alternative windows (0.5-180 s, 2-90 s, 1-60 s). The number excluded per group is always reported (error-rate guardrail, limit 10 % per group).

## Data pipeline
`codes.txt` (result codes) -> `python src/import_responses.py` -> `data/raw/pilot_run.jsonl` -> `python src/main.py --config configs/config.yaml` -> `data/processed/`, `reports/figures/`.

## Ethics
This is a minimal-risk classroom pilot. Formal ethics-board approval has not been obtained unless stated otherwise by the course instructor; the instructor is informed of the procedure. Minimal-risk, anonymous, voluntary study; no real phishing links or pages; participants may stop at any time; debriefing is shown to everyone. Participants are not identifiable from the published data.

## Known limitations
Convenience sample; intention measured instead of real behaviour; the page cannot prevent one person from participating twice on different devices; a participant who knows the purpose may behave differently; random assignment may produce unequal group sizes.
