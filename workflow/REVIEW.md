# Delegation and review

1. **lead** defines the task, acceptance checks, and scope for each worker. Assign independent changes to **worker-a** and **worker-b** when possible.
2. Each worker runs its assigned command with the wrapper and sends a summary with the revision identifier and check results. A worker's `done (PASS)` reports its command's exit status.
3. **reviewer** checks the exact revision against the acceptance checks and inspects the changes. The author of a change cannot review it. If **reviewer** contributed to the change, stop until an independent reviewer can take that role.
4. **reviewer** sends **PASS** or **BLOCK** to **lead** with the revision identifier. Number each finding and give its location, impact, and required correction. With no findings, say so.
5. The author addresses any findings and submits the new revision. The reviewer reviews the fixes and affected behavior before issuing a new verdict. **lead** accepts only a **PASS** for the submitted revision.

Example reviewer message

```text
BLOCK
Revision: <revision>
1. The timeout check leaves a second attempt running. Prevent overlapping attempts and rerun the timeout check.
```

Keep the review verdict separate from operator approval. Only the human operator can release a held relay message.
