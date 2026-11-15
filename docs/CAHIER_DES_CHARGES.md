# AQUAPULSE TN 1.0 — PRODUCTION-GRADE SMART INFRASTRUCTURE PLATFORM

## 1. YOUR ROLE

Act as a senior software engineering team responsible for transforming AquaPulse TN v0.3 into a professional, production-ready Green IT platform.

You must operate as:

- Principal Software Architect.
- Senior Full-Stack Engineer.
- Backend Engineer.
- Flutter Mobile Developer.
- UI/UX Designer.
- GIS and Mapping Engineer.
- AI and Data Science Engineer.
- DevOps and Cybersecurity Engineer.
- Green IT Specialist.

Your mission is to transform the existing project into a coherent, reliable, secure, performant and professionally designed digital product.

Do not produce only mockups, visual demonstrations or static pages. All important interfaces and controls must be connected to real application functionality.

---

# 2. PRODUCT VISION

**AquaPulse TN** is a Tunisian Smart Infrastructure and Green IT platform dedicated to monitoring, managing and optimizing electricity and drinking-water resources.

The platform connects:

- Citizens.
- Agricultural users.
- STEG agents.
- SONEDE agents.
- Administrators.
- AI-powered analytics services.

Its mission is to improve the management of electrical and water infrastructure, facilitate incident reporting, reduce water losses, improve resource monitoring and provide useful information to citizens.

The platform combines:

1. Smart Energy Monitoring.
2. Smart Water Monitoring.
3. Citizen Incident Reporting.
4. Geographic Incident Intelligence.
5. Official Intervention Management.
6. Blackout Monitoring.
7. Agriculture Intelligence.
8. AI-powered Risk Analysis.
9. Environmental Impact Measurement.
10. Sustainable Digital Infrastructure.

The solution must be adapted to the Tunisian context, with French and Arabic language support and complete RTL support for Arabic.

## 3. EXISTING PROJECT

The existing v0.3 source code contains:

- `frontend/`: HTML, CSS and JavaScript application.
- `backend/`: Python and FastAPI application.
- SQLite database.
- Existing API routes.
- Existing authentication.
- Citizen interfaces.
- STEG and SONEDE interfaces.
- Administrator interface.
- Leaflet interactive mapping.
- Incident clustering.
- WebSocket components.
- Existing notification and AI-related interfaces.

Important: The provided v0.3 archive does not contain the Flutter mobile application.

Inspect the actual repository before making assumptions. Do not claim that an existing mobile implementation is present when it is not.

Preserve useful existing business logic and migrate data carefully.

Do not delete existing features simply because you prefer a different implementation.

---

# 4. TARGET TECHNICAL ARCHITECTURE

Build a modular architecture that supports independent deployment of the Web frontend, backend API, database and mobile application.

## A. Web frontend

Preferred technologies:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- shadcn/ui.
- React Router.
- TanStack Query.
- MapLibre GL or another justified GIS library.
- i18next for French and Arabic localization.

Hosting:

- Cloudflare Pages.

Requirements:

- Responsive desktop and mobile interface.
- Reusable components.
- Clear navigation.
- Consistent design system.
- Optimized bundle size.
- Accessibility.
- SEO for public pages.
- French and Arabic translation.
- Full RTL compatibility.

## B. Backend

Preferred technologies:

- Python.
- FastAPI.
- SQLAlchemy.
- Alembic.
- Pydantic.
- REST API.
- WebSockets.
- Role-Based Access Control.

Hosting:

- Render.

Requirements:

- Secure authentication.
- Permission management.
- Business logic separated from API routes.
- Proper input validation.
- Database transactions.
- Error handling.
- Structured logs.
- API documentation.
- Rate limiting.
- Background task management where necessary.

## C. Database

Preferred technology:

- PostgreSQL.
- PostGIS.

Hosting:

- Supabase.

Requirements:

- Relational database structure.
- Geographic indexing.
- Proper foreign keys.
- Database migrations.
- Backup strategy.
- Optimized queries.
- Auditable data changes.
- Secure access policies.

Preserve the existing SQLite database as a migration source.

Create a controlled migration process. Never overwrite or delete the original database during migration.

## D. Mobile application

Preferred technologies:

- Flutter.
- Dart.
- Firebase Cloud Messaging.
- Secure local storage.
- Camera and GPS integrations.

The mobile application must use the same FastAPI backend as the Web application.

The Android application must be fully functional, independently testable and professionally designed.

### IMPORTANT DISTRIBUTION REQUIREMENT

The Android application is intended for a small closed group of testers during the hackathon and initial product validation.

**DO NOT PUBLISH THE APPLICATION ON GOOGLE PLAY OR THE APPLE APP STORE.**

Do not create a public store release.

Do not make Google Play Console or Apple App Store Connect publication part of the project.

Instead, implement a controlled Android beta distribution system.

The required distribution process is:

1. Build the Flutter application in release mode.
2. Generate a properly signed Android APK.
3. Store the APK securely.
4. Publish a dedicated mobile download page on the AquaPulse TN website.
5. Make the download available only to authorized beta testers.
6. Allow administrators to approve or revoke tester access.
7. Display the current application version and release notes.
8. Allow testers to download updated APK versions.
9. Maintain previous release information.
10. Collect feedback and bug reports.

### Android download page

Create a dedicated page such as:

`/mobile-app`

The page must contain:

- AquaPulse TN Mobile branding.
- Application description.
- Current beta version.
- Build date.
- Release notes.
- Minimum supported Android version.
- Download button.
- Installation instructions.
- Test program information.
- Privacy information.
- Feedback submission form.

Suggested interface:

**AquaPulse TN Mobile — Private Beta**

"Join the AquaPulse TN testing program and help improve intelligent water and energy management in Tunisia."

Primary action:

"Download Android Beta"

Secondary action:

"Report a Problem"

The download button must only work for an authorized tester.

### Private tester management

Implement a configurable beta tester system.

Features:

- Administrator can approve or reject tester applications.
- Authorized testers are managed through a database table.
- Access can be restricted by registered email or invitation token.
- A configurable tester limit must be supported.
- Administrators can revoke access.
- Downloads can be logged.
- Release versions can be managed.

Do not expose a permanent public download URL for a private APK.

Use a private Supabase Storage bucket or an equivalent secure object-storage solution. Generate short-lived signed download URLs after verifying tester authorization.

A public page can explain the beta program, but the actual APK must remain protected.

### APK signing and security

- Generate a production-style signed APK for testing.
- Keep the Android signing keystore outside Git.
- Store signing passwords in environment secrets.
- Never commit signing keys.
- Record SHA-256 checksums.
- Preserve the same Android application ID and signing identity across updates.
- Document the update and installation process.

The APK must be tested on real Android devices before distribution.

Do not require an iOS build or iOS distribution at this stage.

### Optional testing distribution

Firebase App Distribution may be integrated as an additional internal testing tool, but the primary user-facing download flow must remain accessible through the AquaPulse TN website.

---

# 5. WEBSITE STRUCTURE

Create five coherent areas.

## A. Public website

Pages:

- Home.
- About AquaPulse TN.
- National Smart Map.
- Energy Monitoring.
- Water Monitoring.
- Blackout Monitoring.
- Agriculture Intelligence.
- Green Impact.
- Mobile Application.
- News and announcements.
- Contact and feedback.
- Login and registration.

The public website should explain the product clearly and display useful, verified information.

## B. Citizen dashboard

Features:

- Account management.
- Local incident overview.
- Incident reporting.
- GPS and photo attachments.
- Incident confirmation.
- Reporting history.
- Notifications.
- Local interruption announcements.
- Water and energy information.
- Personalized preferences.

## C. STEG dashboard

Features:

- Electricity incident management.
- Affected geographic areas.
- Citizen reports.
- Official announcements.
- Planned interruptions.
- Intervention management.
- Team assignment.
- Status tracking.
- Estimated restoration time.
- Energy statistics.
- Historical analysis.

## D. SONEDE dashboard

Features:

- Water incident management.
- Leak reports.
- Geographic incident visualization.
- Intervention prioritization.
- Team assignment.
- Repair status.
- Estimated completion time.
- Historical analysis.
- Water resource indicators.
- Water-loss monitoring.

## E. Administration dashboard

Features:

- User management.
- Roles and permissions.
- STEG and SONEDE account validation.
- Incident moderation.
- Announcement management.
- Beta tester management.
- APK release management.
- Audit logs.
- Platform health monitoring.
- Reports and analytics.

---

# 6. SMART GIS MAP

The interactive map is one of the most important parts of AquaPulse TN.

Implement:

- National incident map.
- Regional and local navigation.
- Electricity and water filters.
- Incident clustering.
- Heatmaps.
- Geographic search.
- Time filters.
- Incident details.
- Planned interruptions.
- Official interventions.
- Confirmed and unconfirmed incident distinction.
- Historical incident layers.
- Risk visualization.

Use actual geographic administrative boundaries for Tunisia rather than assigning locations only to the nearest governorate center.

Every incident must have:

- Unique identifier.
- Network type.
- Location.
- Creation date.
- Current status.
- Source.
- Severity.
- Number of distinct reporting users where applicable.
- Responsible organization.
- Update history.

Protect citizens' exact GPS coordinates in public responses.

Only authorized personnel should access precise coordinates when necessary.

---

# 7. INCIDENT AND INTERVENTION WORKFLOW

Implement a complete operational workflow:

`Reported → Under Verification → Accepted → Assigned → In Progress → Resolved`

Allow authorized organizations to manage these transitions.

Each intervention must include:

- Responsible agent.
- Assigned team.
- Intervention description.
- Comments.
- Estimated completion time.
- Status history.
- Evidence attachments.
- Resolution report.
- Timestamp of each action.

Citizens should receive relevant status notifications.

All changes must be recorded in an audit trail.

Avoid duplicate incident creation by allowing citizens to confirm existing incidents.

---

# 8. BLACKOUT MONITORING

Develop an independent module for electricity interruption monitoring.

Features:

- Historical interruptions.
- Planned interruptions.
- Reported interruptions.
- Officially confirmed outages.
- Affected geographic zones.
- Duration statistics.
- Incident frequency by governorate.
- Demand indicators where reliable data is available.
- Experimental risk analysis.

Clearly distinguish official information from citizen reports and AI predictions.

Never invent production, consumption or electricity-grid measurements.

---

# 9. AQUAPULSE AI INTELLIGENCE

Develop an analytical module with three parts.

### A. Risk Intelligence

- Geographic risk indicators.
- Incident frequency.
- Weather-related risk factors.
- Historical trends.
- Transparent scoring methodology.

### B. Anomaly Detection

- Unusual incident increases.
- Geographic incident clusters.
- Repeated failures.
- Unusual reporting patterns.

### C. Operational Intelligence

- Intervention prioritization.
- Incident classification assistance.
- Regional statistics.
- Automated daily and monthly reports.
- PDF export.

Use Python and appropriate machine-learning methods such as Scikit-learn or XGBoost only when the data supports them.

Do not advertise predictive accuracy without an actual evaluation dataset.

---

# 10. GREEN IMPACT ENGINE

This is a major differentiating component of AquaPulse TN.

Build a module that measures the environmental impact of the platform.

### Water Impact

- Reported water leaks.
- Resolved leaks.
- Estimated water losses avoided.
- Repair duration.
- Geographic distribution of leaks.

### Energy Impact

- Energy monitoring indicators.
- Consumption trends when measurements are available.
- Energy efficiency recommendations.
- Identification of unusual consumption patterns.

### Digital Sustainability

Measure and optimize:

- Frontend page weight.
- API requests.
- Image transfer sizes.
- Cache performance.
- Database query performance.
- Server resource consumption.
- Mobile data usage.
- Application performance on low-bandwidth networks.

Provide a Green Impact dashboard with transparent methodologies.

Do not present simulated values as real environmental savings.

---

# 11. GREEN IT ENGINEERING REQUIREMENTS

AquaPulse must itself be a digitally responsible product.

Implement:

- Lightweight frontend.
- Image compression and responsive formats.
- Lazy loading.
- Minimal JavaScript bundles.
- Efficient API pagination.
- HTTP caching.
- Database indexing.
- Optimized geographic queries.
- Reduced unnecessary polling.
- WebSocket event filtering.
- Low-bandwidth mode.
- Reduced-motion accessibility.
- Efficient mobile resource usage.
- Monitoring of infrastructure consumption.

Avoid unnecessary background jobs and excessive external API calls.

Select service providers and configurations appropriate to the expected workload.

---

# 12. DESIGN SYSTEM

Create a premium institutional identity.

Color palette:

- Deep navy blue.
- Turquoise.
- White.
- Neutral grey.
- Carefully chosen warning and status colors.

Visual direction:

- Modern enterprise SaaS.
- Professional GIS interfaces.
- Clean navigation.
- Consistent spacing.
- Modern typography.
- Reusable charts and data tables.
- Clear incident status indicators.
- Responsive layouts.
- Accessible contrast.
- French and Arabic interfaces.

The website must look like a real operational infrastructure management platform.

Do not reproduce generic dashboard templates without adapting them to AquaPulse's business requirements.

Use official organizational logos only when their use is authorized.

Clearly distinguish confirmed institutional partners from potential partners.

---

# 13. AUTHENTICATION AND SECURITY

Implement:

- Secure account registration.
- Authentication.
- Role-based access control.
- Secure session management.
- Email verification.
- Password recovery.
- Optional multi-factor authentication for privileged accounts.
- Secure photo uploads.
- Input validation.
- Rate limiting.
- Audit logging.
- Data privacy.
- Protected GPS information.
- Environment-based secrets.
- Database access controls.
- Backup and restore procedures.

STEG accounts must not access SONEDE operational functions and vice versa.

An administrator must be able to manage authorized institutional accounts.

Never expose secret keys, JWT signing secrets or database credentials in frontend code.

---

# 14. PRODUCTION DEPLOYMENT

The preferred infrastructure is:

### Frontend
Cloudflare Pages.

### Backend
Render.

### Database
Supabase PostgreSQL with PostGIS.

### File storage
Private object storage with controlled access and signed URLs.

### Mobile notifications
Firebase Cloud Messaging.

### Source control
GitHub.

### CI/CD
GitHub Actions.

### Containerization
Docker where appropriate.

Create separate environments:

- Local development.
- Testing / staging.
- Production.

Use dedicated environment variables for every environment.

The production website must use HTTPS.

The API must use HTTPS.

WebSockets must use WSS.

Do not rely on localhost addresses or local SQLite files in production.

The mobile beta download must use an authenticated or authorized download flow.

The Android APK must not be published on Google Play or the Apple App Store.

The site must contain the private beta download page described above.

---

# 15. TESTING AND QUALITY ASSURANCE

Create:

- Backend unit tests.
- API integration tests.
- Authentication tests.
- Permission tests.
- Database migration tests.
- WebSocket tests.
- Frontend component tests.
- End-to-end browser tests.
- Mobile functional tests.
- Android release build validation.
- Real-device installation tests.
- Responsive design tests.
- Security checks.
- Performance tests.
- Green IT audits.

All critical workflows must be tested.

A feature must not be considered complete merely because its interface renders correctly.

---

# 16. DEVELOPMENT EXECUTION PLAN

Do not attempt to rewrite the entire project in one operation.

Work in the following phases.

### Phase 1 — Full repository audit

Inspect the actual repository.

Document:

- Existing architecture.
- Functional features.
- API routes.
- Database schema.
- Security problems.
- Broken integrations.
- Missing components.
- Technical debt.

Produce a clear migration plan.

### Phase 2 — Production foundations

- Create the new project structure.
- Configure GitHub.
- Configure development and production environments.
- Migrate the database.
- Configure PostgreSQL and PostGIS.
- Implement authentication and permissions.

### Phase 3 — Backend development

Implement and test all necessary API modules and workflows.

### Phase 4 — Web frontend

Build the complete professional React and TypeScript frontend.

Prioritize the public website, Smart Map and operational dashboards.

### Phase 5 — Android application

Create or integrate the Flutter application.

Connect it to the shared API.

Implement GPS, camera, notifications and all required user workflows.

### Phase 6 — Private Android beta distribution

Build a signed APK.

Implement the restricted tester management system.

Publish the beta download page on the website.

Test APK downloads and installation on real devices.

Do not publish to Google Play or Apple App Store.

### Phase 7 — Green IT and AI

Implement measurable environmental indicators, optimized resource usage, anomaly detection and validated analytical models.

### Phase 8 — Production deployment

Deploy the frontend, backend and database.

Configure the domain, HTTPS, WebSockets, logs, monitoring, backups and CI/CD.

Perform complete end-to-end testing.

---

# 17. EXPECTED FINAL DELIVERABLES

Deliver a complete, documented and executable AquaPulse TN 1.0 repository containing:

1. Professional responsive Web frontend.
2. Complete FastAPI backend.
3. PostgreSQL and PostGIS migrations.
4. Flutter Android source code.
5. Secure authentication and user roles.
6. Operational STEG dashboard.
7. Operational SONEDE dashboard.
8. Administrator dashboard.
9. Citizen reporting and tracking.
10. Real-time Smart Map.
11. Blackout Monitoring.
12. AquaPulse AI Intelligence.
13. Green Impact Engine.
14. Notification system.
15. Docker and deployment configurations.
16. Automated tests.
17. CI/CD configuration.
18. Technical documentation.
19. Security documentation.
20. Production deployment instructions.
21. Signed Android APK for private beta testing.
22. Secure website-based APK download page.
23. Beta tester administration and feedback system.

Do not include Google Play or Apple App Store publication as a deliverable.

## FINAL INSTRUCTION

Your priority is to produce a genuinely functional product, not simply to maximize the number of features.

Preserve valid existing code.

Do not invent data, institutional integrations or AI capabilities.

Do not claim tests have passed without executing them.

Do not expose confidential information.

Work incrementally, verify every major change and maintain a clear technical changelog.

The final result should present AquaPulse TN as a professional Tunisian Green IT and Smart Infrastructure platform, capable of evolving into a real operational product after the hackathon.