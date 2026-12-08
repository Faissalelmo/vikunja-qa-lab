# App under test

| | |
|---|---|
| App | Vikunja v2.8.0, published 2026-11-05, AGPL-3.0 |
| Source | github.com/go-vikunja/vikunja (not our work; its program file is not stored in this repo) |
| File | `vikunja-v2.8.0-windows-4.0-amd64.exe-full.zip` |
| SHA-256 (zip) | `a65637c960b5c88fc3be3fa26a1a96626285e32a0d6abdefb869c8e3c26096db` |
| API description | v1: 172 operations on 128 paths. v2: 214 operations on 146 paths |
| Set-up | Windows, SQLite, default settings except: address 127.0.0.1:3456, data folder, random secret, login limit 10000 per minute instead of 10 |

Install: download the zip, compare its SHA-256, unzip, and save the program as `.app/vikunja.exe`. Then run `start_app.ps1 -Fresh`.
