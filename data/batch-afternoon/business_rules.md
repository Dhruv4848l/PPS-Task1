# Business rules

## Our team

| Name | Role |
|---|---|
| Asha | AI voice agent. Makes the first call to every new lead. Writes auto notes at the end of the call. |
| Karan | Sales. |
| Nikhil | Developer. |

## Working hours

- Working days: Monday to Saturday, 10:00 to 19:00. Sunday is off.
- A call-back that lands on a Sunday moves to Monday at the same time.

## Call-back times

| The lead says | Time |
|---|---|
| morning | 11:00 |
| afternoon | 15:00 |
| evening | 18:00 |
| no time given | 11:00 |
| an exact time (for example "4:30") | that time |

- "after X" means the next working day after X.
- A vague range ("first week of a month", "next week") means the first working day of that range.
- Write every date and time as `YYYY-MM-DD HH:MM` (24-hour clock).

## Lead quality after call 1

Rate each lead once, from call 1 only.

| Quality | Rule |
|---|---|
| Hot | rules clear + budget fits our price list + deadline given |
| Warm | 2 of those 3 |
| Cold | 0 or 1 of those 3 |
| Junk | wants guaranteed profit or tips, or is not our work, or budget is below the minimum job price |

## Lead status values

Use one of these for `latest_status`:

`new`, `call_back`, `quoted`, `waiting_payment`, `advance_paid`, `paid_in_development`, `delivered`, `revision_in_progress`, `on_hold`, `closed_junk`, `closed_lost`.

## Other rules

- Calls are the source of truth. If two calls disagree, the most recent call wins.
- When something is unclear, mark `needs_human = yes` and write the reason. Do not guess.
- `next_step_owner` is `sales`, `developer`, or `none`.
- All money is in INR, written as a whole number (for example `7000`).
