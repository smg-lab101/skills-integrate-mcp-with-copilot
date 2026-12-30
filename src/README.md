# Mergington High School Activities API

A simple FastAPI application for browsing extracurricular activities and managing registrations with role-based access.

## Features

- View all available extracurricular activities
- Sign in with a configured student, teacher, or administrator account
- Allow teachers and administrators to manage activity registrations
- Use short-lived, revocable server-side sessions

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Configure accounts using a secret environment variable. Passwords must be 12 to 1024 characters:

   ```
   export AUTH_USERS='[{"email":"teacher@mergington.edu","password":"replace-with-a-long-secret","role":"teacher"},{"email":"student@mergington.edu","password":"another-long-secret","role":"student"}]'
   ```

   Supported roles are `student`, `teacher`, and `administrator`. Without `AUTH_USERS`, public activity browsing remains available, but sign-in and registration changes are disabled. Keep account secrets in a deployment secret manager; do not commit them.

3. For local HTTP development, allow a non-secure cookie and run the API from this directory:

   ```
   export AUTH_COOKIE_SECURE=false
   uvicorn app:app --reload
   ```

   In production, leave `AUTH_COOKIE_SECURE` at its default (`true`) and serve the app over HTTPS. Access sessions expire after 15 minutes by default. Set `ACCESS_TOKEN_TTL_SECONDS` to a value from 60 through 3600 to change the lifetime.

4. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                        |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------ |
| GET    | `/activities`                                                     | Public activity list and participant details                      |
| GET    | `/auth/me`                                                        | Current identity and role, or the `guest` role                     |
| POST   | `/auth/login`                                                     | Authenticate and set an HTTP-only session cookie                   |
| POST   | `/auth/logout`                                                    | Revoke the active session and clear its cookie                     |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Add a participant (teacher or administrator session required)       |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Remove a participant (teacher or administrator session required) |

The local authentication flow uses short-lived opaque session cookies with `HttpOnly`, `SameSite=Strict`, and `Secure` by default. Passwords are hashed with scrypt at startup, and logout revokes the server-side session immediately. Sessions are held in memory, so this implementation is intended for a single-process deployment; use a shared session store before running multiple workers. No external OAuth provider is configured.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
