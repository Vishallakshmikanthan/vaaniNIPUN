# Plain-Language Classroom Data Flow

> **STATUS: DRAFT, LEGAL REVIEW PENDING.**  
> Posture: Designed for data minimisation, legal review pending.

## How a Reading Observation Moves Through VaaniNIPUN

```mermaid
flowchart LR
    A["Child Reads Aloud (Calm Sheet)"] --> B["Teacher Device (L0 Tap or Local Engine)"]
    B --> C["Disaggregated Observation & 4-Level Rubric"]
    C --> D["School Database (org_path Isolated)"]
    D --> E["One-Page Family Slip (PDF / Print / Teacher Phone Share)"]
```

1. **During Reading:** In default production mode (`Manual-Assist L0`), no audio leaves the classroom or is recorded to disk. If server dual-pass audio is explicitly used, the audio buffer is zero-wiped in RAM (`AUDIO_RETENTION_DAYS=0`).
2. **Browser Speech Warning:** If a teacher manually switches to Browser WebSpeech, audio may be sent to the browser vendor (Google/Microsoft/Apple). VaaniNIPUN keeps Manual-Assist as the production default and displays a clear warning before WebSpeech is selected.
3. **Storage:** Only reading speed, word-level observation marks, 4 comprehension responses, teacher rubric levels (`Level I`–`IV`), and pseudonymous/classroom roster fields are stored.
4. **Parent Sharing:** One-page family reports are printed or shared from the teacher's own phone via a prefilled message link — guardian phone numbers are **never** entered into or stored by VaaniNIPUN.
5. **Block/District Views:** Block Resource Persons see anonymised language cohorts only when at least 10 students (`k >= 10`) are present.
