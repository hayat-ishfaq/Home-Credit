# Delivery verification

The original scope commit was already on [main](https://github.com/hayat-ishfaq/Home-Credit/commit/d6482d7). The working tree was clean at intake.

| Check | Observed result | Evidence |
|---|---|---|
| Local research scoring | An analyst signed in, reloaded the page, validated an empty form, loaded a synthetic applicant, and scored both variants. Standard returned 5.5% and thin-file 7.0%. A failed network request cleared the scores and displayed the backend error. | [Local browser capture](screenshots/applicant-comparison.png) |
| API permissions and persistence | Unauthenticated requests returned 401. Admin scoring returned 403. Analysts and risk managers scored successfully. Atomic compact comparisons matched the individual scores and recorded both variants. | [Endpoint tests](../backend/tests/test_score.py) |
| CI repair | Adding the pinned HTTP client allowed FastAPI tests to collect. The backend, frontend and image-build jobs passed. Images were built on the runner without a registry push. | [First green workflow](https://github.com/hayat-ishfaq/Home-Credit/actions/runs/48801806349) |
| Containers | The GitHub Linux runner validated Compose, built and started the services, and checked both artifact manifests in the API container. PostgreSQL, API and frontend reported healthy. The API started on 0.0.0.0:8000. | [Compose status](evidence/compose/compose-status.txt), [container job](https://github.com/hayat-ishfaq/Home-Credit/actions/runs/48803179859/job/150046381337) |
| Compose frontend | The Next.js proxy reached FastAPI. The browser restored the signed-in session and compared both real model responses using the synthetic applicant. | [Proxy response](evidence/compose/proxy-health.json), [Compose browser capture](evidence/compose/applicant-comparison.png) |
| Static hosting | The repository root, score and comparison routes returned HTTP 200 and displayed the offline notice. | [Pages site](https://hayat-ishfaq.github.io/Home-Credit/), [deployment](https://github.com/hayat-ishfaq/Home-Credit/actions/runs/48803179930), [browser capture](screenshots/pages-offline.png) |

## Integration fixes

- Compose now sends the browser through the same-origin API proxy. Its refresh cookie path includes the proxy prefix so a reload preserves the session.
- A frontend health check complements the existing database and backend checks. Compose runtime evidence comes from the Linux runner. The Windows workstation had no Docker executable.
- Static export uses the repository base path and trailing-slash routes. Prediction history reads an ID from the query string so private records need no build-time enumeration. The server build rewrites legacy history links. Static mode displays its offline status and skips backend requests.
- The Pages site serves the research interface. A publicly reachable scoring API would be necessary to meet the original CL-071 public scoring criterion.
- Five Word planning files and the progress tracker had visible identifying information. The current copies omit personal attribution and student identifiers, including Word author metadata. Earlier public commits retain the original versions.
