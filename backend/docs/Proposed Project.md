# SOFTWARE DEVELOPMENT CAPSTONE PROJECT BRIEFS

**Required Stack: Django • Django REST Framework (DRF) • Flutter (Dart) • PostgreSQL**

### Purpose and Minimum Implementation Standard

Each project requires a functional Django-based administrative web application, REST APIs using Django REST Framework, a PostgreSQL database, and an installable Flutter Android application. The Flutter app must consume actual DRF endpoints and display persisted records. Static screens, hardcoded-only data, or an unintegrated mobile prototype do not meet the minimum standard.

| **System Component**           | **Required Technology**                                                      |
| ------------------------------ | ---------------------------------------------------------------------------- |
| Backend                        | Python / Django                                                              |
| APIs                           | Django REST Framework                                                        |
| Mobile                         | Flutter (Dart), Android target                                               |
| Database                       | PostgreSQL; local SQLite only where offline operation is specified           |
| Web administration             | Django templates, HTML, CSS, JavaScript, Bootstrap/tailwind                  |
| Authentication / security      | Django authentication, DRF-compatible token authentication, role permissions |
| API documentation / tests      | OpenAPI / Swagger; Postman or equivalent                                     |
| Version control / distribution | Git repository, deployable server, release APK                               |

### Contents

1. Campus Facility Maintenance and Service Request Management System

Common technical and documentation requirements • Final submission package • Evaluation rubric

### PROJECT 1: Campus Facility Maintenance and Service Request Management System

#### A. Project Description

A web and mobile system for reporting, assigning, tracking, and resolving maintenance concerns involving campus buildings, classrooms, furniture, electrical and plumbing systems, and IT equipment. Students, faculty, and personnel submit requests in Flutter; administrators use Django to review and assign requests; technicians use Flutter to update assigned tasks and record completed work.

#### B. Project Objectives

1. Develop a centralized platform for campus maintenance requests and resolution tracking.
2. Provide authenticated REST APIs linking the Django backend and Flutter application.
3. Implement task assignment, priority setting, and auditable status transitions.
4. Support photographic documentation and requester visibility into progress.
5. Produce reports on workload, unresolved cases, and completion time.

#### C. Required System Features

| **Module**               | **Minimum Required Functionality**                                               |
| ------------------------ | -------------------------------------------------------------------------------- |
| User and role management | Requester, maintenance administrator, technician; sign-in, profiles, permissions |
| Service requests         | Submit, review, track, and edit eligible pending requests                        |
| Request classification   | Maintenance category, building, room, priority and description                   |
| Images                   | Attach evidence before and after maintenance work                                |
| Assignment               | Assign technician, set priority, and review workload                             |
| Workflow                 | Submitted → Under Review → Assigned → In Progress → Completed → Closed           |
| Technician updates       | Record work performed, completion notes and photos                               |
| Notifications            | In-app request status and assignment updates                                     |
| Audit and reporting      | Time-stamped history, pending requests, completed work,<br><br>turnaround time   |

#### D. Flutter Mobile Application

Requesters submit requests with photos, view their request history and status, and acknowledge resolution. Technicians see their assigned jobs, update progress, add completion evidence, and record work notes.

#### E. Required Deliverables

- Django web administration and PostgreSQL database
- DRF endpoints for requests, assignments, updates, attachments and reports
- Flutter Android requester and technician workflows
- Database ERD and data dictionary
- API specifications and test cases
- Deployed demonstration and source repository

#### F. Student Completion Checklist

| **Check / Evidence**                          | **Check / Evidence**                     |
| --------------------------------------------- | ---------------------------------------- |
| • Role-based login and permissions            | • Request creation and detail retrieval  |
| • Facilities and maintenance categories       | • Photographic attachment and retrieval  |
| • Technician assignment and priority handling | • Valid workflow transitions and history |
| • Requester and technician Flutter workflows  | • Status update visibility               |

| **Check / Evidence**                     | **Check / Evidence**                       |
| ---------------------------------------- | ------------------------------------------ |
| • Administrative dashboard and reporting | • API, authorization and integration tests |
| • Live demonstration on Android and web  |                                            |

## COMMON REQUIREMENTS FOR ALL FIVE PROJECTS

The following minimum requirements apply regardless of the assigned project. Faculty evaluators should verify these requirements using the working application, supporting documentation and tests.

#### Backend and API Checklist

| **Check / Evidence**                                                    | **Check / Evidence**                                                      |
| ----------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| • Django project organized into appropriate applications                | • PostgreSQL models, relationships, constraints and repeatable migrations |
| • DRF endpoints for core CRUD operations and project workflows          | • Server-side authentication and role/object permissions                  |
| • Serializer-based request validation and appropriate HTTP status codes | • Pagination, search/filter where applicable and consistent API errors    |
| • OpenAPI documentation with sample requests/responses                  | • Tests for valid and invalid requests and permission enforcement         |

#### Flutter Mobile Checklist

| **Check / Evidence**                                                       | **Check / Evidence**                                                     |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| • Flutter Android app installs and runs on a physical device or emulator   | • Login/logout and protected requests authenticate against the API       |
| • Role-appropriate screens and navigation                                  | • Actual API data displayed; record creation/update through API requests |
| • Input validation and meaningful loading, empty, offline and error states | • Secure credential storage and expired-session handling                 |
| • Readable layouts across common Android screen sizes                      | • Release APK tested against a deployed backend                          |

#### Documentation and Quality Assurance Checklist

| **Check / Evidence**                                          | **Check / Evidence**                                   |
| ------------------------------------------------------------- | ------------------------------------------------------ |
| • Approved scope, problem statement and measurable objectives | • Software Requirements Specification (SRS)            |
| • Use-case model with essential use-case descriptions         | • System architecture diagram, ERD and data dictionary |
| • Interface wireframes and API endpoint documentation         | • Backend, web and Flutter source code under Git       |
| • Functional, integration and authorization test results      | • Deployment/installation guide and user manual        |
| • End-to-end demonstration with representative sample records |                                                        |

## FINAL CAPSTONE SUBMISSION PACKAGE

| **Deliverable**        | **Minimum Acceptance Evidence**                                             |
| ---------------------- | --------------------------------------------------------------------------- |
| Capstone manuscript    | Problem, objectives, scope, design, implementation, testing and conclusions |
| Backend and web source | Django application, requirements/dependency file and configuration example  |
| API implementation     | Working DRF endpoints and API documentation                                 |
| Flutter source and APK | Complete mobile source and installable Android release                      |
| Database               | Models, migrations and non-sensitive sample data                            |
| Design documents       | Architecture, ERD, data dictionary and use cases                            |
| Test records           | Results for core functionality, integration and access controls             |
| Deployment             | Accessible backend and reliable phone-to-server connection                  |
| Git repository         | Complete project history, README and setup instructions                     |
| Demonstration          | Live complete transaction across Flutter, API, PostgreSQL and Django admin  |

## EVALUATION RUBRIC

| **Criterion**                      | **Weight** | **Evidence**                                                         |
| ---------------------------------- | ---------- | -------------------------------------------------------------------- |
| Functional Completeness            | 25%        | Required functional features and workflows<br><br>operate correctly. |
| Backend and API Implementation     | 20%        | Data models, API quality, authentication<br><br>and authorization.   |
| Flutter Mobile Application         | 20%        | Mobile usability, real integration and error<br><br>handling.        |
| Database Design and Data Integrity | 10%        | Sound schema, constraints, consistency and transaction handling.     |
| Testing and Software Quality       | 10%        | Documented tests and resolved critical defects.                      |
| Technical Documentation            | 10%        | Specifications, diagrams, API references and guidance.               |
| Deployment and Demonstration       | 5%         | Working deployment and verified end-to-end transaction.              |
| TOTAL                              | 100%       |                                                                      |

**Mandatory acceptance demonstration:**

A student must initiate a transaction using Flutter, submit it through DRF, persist the result in PostgreSQL, process or verify it through the Django web interface, and observe the updated result in Flutter. All critical functional and security checks must pass before final acceptance.

Student group:

Project assigned:

Evaluator:

Date: