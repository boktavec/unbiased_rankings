# Project context

Unbiased Rankings is building transparent, reproducible FBS college-football rankings. Rankings should show their formula, use versioned methods, and link each team's rank to the games behind it. The first deliverable is one ranking end to end; see `docs/ARCHITECTURE.md` and `docs/sprints/` for current plans.

The repository is organized around `pipeline/` (data and ranking), `apps/api/`, `apps/web/`, `deploy/`, and `docs/`. Python is used for data and ranking work; TypeScript for the API and frontend. Prefer the existing project patterns and keep the initial system simple. Never commit secrets; use `.env.example` for placeholders and keep real credentials out of Git.

# Starting a user story

When asked to prepare the next story:

1. Check the working tree. Preserve existing user changes; do not switch branches or reset anything if that would disturb them.
2. Pull the latest `main` with a fast-forward update.
3. Identify the next open story in the current sprint from the GitHub Project, using sprint ordering/context in `docs/sprints/` when needed. If the current sprint or next story is ambiguous, ask before choosing.
4. Move the selected story to **In progress** in the GitHub Project.
5. Create a descriptive branch from updated `main`, named `issue-<number>-<short-title>`.
6. Do not begin implementation unless asked. Return the issue number, title, description/acceptance criteria, sprint, estimate, and branch so the user can start.
