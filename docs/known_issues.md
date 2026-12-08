# Open issues when we started (2026-12-03)

Copied from github.com/go-vikunja/vikunja. Check this list, then search the site again, before calling anything a new bug.

| Issue | Title |
|---|---|
| #4528 | CalDAV: tasks can't be moved between projects (MOVE → 501, PUT with existing UID → 404) |
| #4519 | Feature request: Add a calendar view for projects |
| #4513 | api: GET /projects/{project}/views/{view}/buckets always returns count=0 |
| #4512 | SQLite: serial requests intermittently fail with "database is locked" after async listeners write (stale WAL snapshot) |
| #4506 | Old user tokens aren't cleaned up on SQLite when the server timezone is behind UTC |
| #4505 | Updating a task's bucket_id returns the new bucket but doesn't move the task |
| #4504 | CalDAV: RELATED-TO with an unsupported RELTYPE is stored as a parent task |
| #4501 | Todoist migration stores Todoist's login page as the attachment for files hosted on files.todoist.com |
| #4453 | Kanban filter is dropped while a task modal is open |
| #4446 | MCP: expose project_tasks_list as a main tool |
| #4430 | CalDAV: VTODO export includes DTEND, which RFC 5545 does not allow in VTODO |
| #4372 | Removing End Date replaces it with Due Date |
| #4361 | Undo after completing a recurring task advances its due date again |
| #4360 | feat(mcp): return task URLs and manage project share links |
| #4358 | feat(mcp): upload pictures and files as task attachments |
| #4357 | MCP: support OAuth so remote MCP clients (Claude Desktop, claude.ai) can connect |
| #4308 | Project title in the header: replace the dots button with a clickable title |
| #4278 | CalDAV: task dates are exported as UTC, so a date-only reminder comes back as 12:00 AM |
| #4229 | Database connection error when using Docker Swarm |
| #4187 | For the input field on the details screen, you can set a fixed height and add a scrollbar for content that exceeds this height. |
| #4178 | Option to show the project background behind the sidebar and the top bar |
| #4177 | Project backgrounds need an image upload or an Unsplash key |
| #4176 | Project background dialog: add a preview, and make fade and blur sliders instead of the brightness field |
| #4056 | Can't create a related task with the same title as an existing task |
| #4024 | Add optional ScreenContextAgent notes for task activity |
| #3936 | [Feature Request] Ability to convert a task directly into a project |
| #3930 | feat(mcp): support OAuth 2.1 / Protected Resource Metadata for remote MCP clients (ChatGPT, web agents) |
| #3879 | Config option to hide the API URL switcher on the login page |
| #3718 | Desktop App installer for windows (exe, msi) is not signed |
| #3590 | Add a project card image, separate from the project background |
| #3577 | Feature Request: Sequential task chaining / auto-create or schedule next task upon completion |
| #3573 | Feature request: Automatic/fixed sort options for project sidebar (currently manual-only, disrupted by color-coding workflows) |
| #3572 | Feature request: Child projects should inherit color from parent project |
| #3492 | Link previews for external URLs in descriptions and comments |
| #3442 | Fine-Grained Access Control (FGAC) Design Proposal |
| #3413 | [Feature Request]: Support @me and currentUser macros in task assignee filter queries |
| #3397 | Feature request: project-scoped portable export with tasks, comments, attachments, and relations |
| #3396 | Feature request: ETag/conditional GET support for project, label, and user collections |
| #3395 | Feature request: expose attachment content hashes and idempotent upload support |
| #3394 | Feature request: expiring task claims/leases for distributed workers |
| #3393 | Feature request: atomic task update plus evidence comment |
| #3392 | Feature request: support If-Match optimistic concurrency on task writes |
| #3391 | Feature request: server-enforced idempotent task creation with a project-scoped external key |
| #3289 | Allow saving a default sort on project views |
| #3276 | Webhook payload formats (Discord) + task.bucket.updated event |
| #3182 | Add optional finish-to-start dependency auto-scheduling |
| #3166 | Do not send reminders for tasks marked as completed |
| #3019 | run vikunja as a dedicated system user |
| #2921 | Vikunja in docker does not connect to openid server with custom CA |
| #2827 | Bundled frontend can only target one API URL, breaking deployments with multiple ingress hostnames |
| #2826 | Feature Request: Improve Upcoming View for Scheduled Tasks |
| #2745 | bug: project identifier uniqueness is global on shared instances -- common prefixes blocked across all users |
| #2711 | feat: Support better desktop app experience |
| #2698 | feat: user-configurable task identifier format string to expose global task ID in the UI |
| #2696 | Permission inheritance should be configurable by project owners |
| #2695 | Upcoming tasks should show start date tasks |
| #2694 | feat: add GET /tasks/by-ref/{ref} to resolve full task identifiers like TAL-10 |
| #2619 | feat: Clone task on recurrence |
| #2585 | Feature Request: Global background image option for all projects |
| #2521 | feat: Task Time Tracking with Timer, Billable Flag, and Reporting |
| #2381 | Add Task from Email |
| #2377 | Filter Presets |
| #2371 | Allow tasks to have a 'not requited / applicable state' |
| #2365 | Better notification system for new tasks/comments |
| #2323 | feat: Add TLS client certificate options to the mailer connection |
| #2321 | feat: Add TLS options to the Redis connection |
| #2256 | Display Context (Project/Parent) in Task Relation Search |
| #2243 | Feature Request: Move Bucket Between Projects/Boards |
| #2242 | Feature Request: Move Task with Destination Bucket Selection |
| #2240 | Feature Request: Duplicate Bucket |
| #2235 | Show the bucket name in addition to the Project in the Overview menu |
| #2234 | Enhancements to recurring events |
| #2220 | Add Healthcheck to Dockerfile |
| #2203 | Adding Cron Parsing for Repeating Intervals |
| #2194 | Blocked tasks can be marked completed |
| #2191 | avatar from authentik in base64 |
| #2184 | [Feature Request] Background Blur |
| #2183 | Filter option for task relations - filtering out blocking tasks |
| #2174 | Mobile view: "Mark task done" should be easier to find |
| #2164 | Slack Webhook Support |
| #2158 | Openid SSO back channel log out endpoint |
| #2151 | Improvements on dropdown for "New task relation" |
| #2139 | Add status metadata to projects |
| #2117 | LIKE filter in Kanban view issue |
| #2101 | Filter on task bucket name |
| #2086 | Project views with tasks from other (sub)project |
| #2085 | Add sorting to Kanban buckets |
| #2061 | Notification when user is made a team admin (and broader notifications control) |
| #2051 | [Feature Request] Ability to define or save a "Default Kanban View" for new projects |
| #2041 | Add an option to change the checkbox color instead of adding text for priority |
| #2023 | Project level labels |
| #2011 | [UI/UX] Add a drop-down list of all labels by clicking on the icon/button in the task label selection field |
| #1993 | Webhook payload does not include bucket_id when tasks are moved between buckets |
| #1916 | Ability to add multiple due dates to a single task |
| #1906 | Task status for metrics |
| #1876 | Pinned section for completed items |
| #1875 | Collapsible subtasks lists in task list view |
| #1874 | Manual ordering of subtasks |
| #1873 | My Day view |
| #1872 | Configurable Behaviour for repeat tasks |
| #1865 | Infinite scrolling |
| #1861 | Subtask filter with task |
| #1747 | Buckets should be available in other views |
| #1714 | Upcoming sort "show tasks without date" should prioritize priority |
| #1684 | Adjustments to shortcuts |
| #1648 | I hope to be able to customize the email notification template |
| #1646 | Assigning a Task without Assigning the Project |
| #1630 | pin favorited tasks to the top of the list |
| #1588 | Import from SuperProductivity |
| #1529 | Display tasks from subprojects. |
| #1520 | Create Card from Subtask for better GTD |
| #1508 | Project title is truncated on PWA |
| #1501 | Add OpenID Connect PKCE Support |
| #1483 | Default my open Tasks filter |
| #1460 | Live state synchronization of projects using websockets |
| #1449 | Query tasks with unset due date |
| #1440 | Putting Projects On Hold |
| #1436 | Make task id less prominent in kanban |
| #1419 | Save upcoming settings |
| #1399 | Implement SCIM |
| #1397 | forcetotp |
| #1390 | Default Bucket Modes based on properties |
| #1388 | Assignee Roles |
| #1383 | More Quick Actions |
| #1381 | Icon Status for User profile |
| #1369 | More precise settings for the recurrence of a task |
| #1364 | Week and month calendar view in overview, like todoist |
| #1285 | Finishing a task should set the progress to 100% |
| #898 | [Feature] Repeat tasks not resetting progress |
| #897 | Config file locations should follow `service.rootpath` set in a config |
| #576 | Implement Detailed Revision History for Tasks Including Status, Assignee, and Other Changes |
| #565 | Unable to have anything beyond done bucket in Kanban |
| #561 | Attachments don't sync via CalDAV |
| #560 | Use user timezone for time and date display |
| #559 | Sub Project improvement views |
| #558 | CALDAV / iCAL Libraries Out of Date |
| #555 | Import from nextcloud (ics)? |
| #551 | Vibrate on marked as done |
| #550 | Create a new service that tracks every user mutation |
| #548 | Make username optional |
| #547 | User image is blurry on high dpi device |
| #546 | [mail] Replace logo with SVG |
| #545 | Allow tasks list to use full width |
| #543 | CalDAV - Sync repeat tasks |
| #541 | Save redirect for last visited before login in the url instead of local storage |
| #540 | Adapt `ProjectsNavigation` to display child projects in project views |
| #539 | Refactor `ListProjects.vue` and `ProjectsNavigation` so that  one can expand the projects list in the sidebar to a full view so that one can use the full screen width to manage projects |
| #537 | Add endpoint to get a single bucket |
| #534 | API docs: distinction between `GET` and `PUT` (and `POST`) entity types |
| #533 | refactor: services: add compile-time checks for existence of CRUD methods |
| #532 | Activity log |
| #531 | automatic time based grouping views (calendar / date related view) |
| #530 | GitLab issue sync |
| #529 | due today ends at 15:00 |
| #527 | Feature request: Gantt view: Width should scale with hours, not days |
| #524 | Improvements for Link Sharing Modal |
| #522 | Configure E-Mail Notifications |
| #521 | Persist view type of lists |
| #520 | Gantt easy panning |
| #518 | [FR] - Option to define the max Items per Page (Paging) |
| #516 | [FR] - List: Table Filter settings persistent |
| #515 | Option to return detailed error messages |
| #514 | [FR] Quick Add Magic - Available for editing tasks |
| #507 | Allow "admin" users to edit labels they don't own |
| #505 | Fix typecheck warnings and remove `failure ignore` from drone step |
| #502 | Move bulma-css-variables to @bulvar/bulma |
| #498 | Merge FilterNew and FilterEdit |
| #497 | Separate dialogs from popovers |
| #496 | Merge styles from all tags / labels |
| #492 | Quick Add Magick: Support localized date formats |
| #491 | List-specific tags/labels |
| #490 | [Feature] Templates |
| #489 | Automatically fetch site title from url |
| #488 | Render markdown in title |
| #487 | [Feature Request] Allow choosing existing backgrounds from the same namespace (or all the user has access to) |
| #486 | [Feature Request] Single color backgrounds for lists |
| #485 | Ability to use PWA without internet connection |
| #484 | [Feature Request] Unauthenticated, but hard-to-guess caldav URLs |
| #483 | Done bucket behaviour |
| #479 | [Feature Request] Add Customization to the UI |
| #478 | Show badge for blocked tasks |
| #474 | feature: delete all completed tasks |
| #438 | Dependency Dashboard |
| #408 | Read-only users can't comment |
| #364 | OIDC Connect - issuer did not match the issuer returned by provider |
| #347 | Repeating tasks in kanban views should be moved to the default bucket when done |
| #336 | Simplify adding subtasks |
| #227 | Feature Request: Support for rendering math expressions |
| #134 | Auto Refresh When Task Marked Complete in Web Interface |
| #120 | Custom Fields |
| #46 | Set estimated time |
| #38 | Create task using quick add magic via the api |
| #32 | Let user edit only 1 card in the list |
| #118 | Real-time Sync between users |
| #117 | [FR] Add capabilities to receive 'share' intents |
| #26 | Using Vikunja as a caldav client |
| #114 | Bulk edit for tasks |
| #8 | Apprise Integration |
