# Backslash Zero (\0): to-do for later

> Things we've decided to do **later**, so they don't get lost. Current focus (decided 2 Dec 2026): the backend for **individual users** and **storage providers (hosts)**, built one module at a time.

## Later

- [ ] **Company / start-up accounts.** The front-end (`D:\Claude\bz-app`) already has company sign-up (work-email check, domain DNS check) and lands on an "under construction" screen. Nothing in `CONTRACT.md` covers companies yet. Still to design:
  - team members and roles under one company account
  - domain ownership check (the `bz-verify=<random>` TXT record the front-end already shows)
  - company billing (pooled storage, invoices)
  - any change to the API or database goes through `CONTRACT-CHANGES.md`
