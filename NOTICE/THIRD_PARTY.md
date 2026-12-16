# Third-party notices

CareerAgent is source-available for review, not licensed for redistribution. The terms below apply to the identified third-party materials independently. For exact notices, consult the original package or upstream licence at the recorded version.

## Borrowed material and sources

| Material | Licence or access terms |
| --- | --- |
| [JobBloom](https://github.com/AmanKumarChouhan/jobbloom) | Pixel UI, parts of the job-provider implementation, employer directory, ntfy helper and the pixel artwork shown in the demo screenshots. The owner confirmed permission to integrate. There is no published upstream licence on record. Written permission and its scope are pending. |
| [job-boards seed](https://github.com/mherzog4/job-boards/tree/da7885cff552c513319318f2f31ed23f049f426e) | MIT for the seed code and files. [Copyright and notice](../docs/job-boards-LICENSE.txt). Employer postings have separate terms. |
| [Common Crawl index](https://index.commoncrawl.org/) | [Common Crawl Terms of Use](https://commoncrawl.org/terms-of-use). URL identifiers only. The crawl does not convey rights to underlying employer material. |
| [SearXNG](https://github.com/searxng/searxng) | AGPL-3.0-or-later. Optional external self-hosted search service. No SearXNG code is bundled. Use only permitted engines and terms. |
| [Job Board Aggregator](https://github.com/Riley-Dorrington/job-board-aggregator) | CC BY-NC reference only. Its code and data are not imported. |
| JobSpy, FreeHire, JobAggregator, Scrapy, Trafilatura | Discovery research references only. No code or datasets are imported. |
| [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html), [Lever Postings API](https://github.com/lever/postings-api), [Ashby Public Job Posting API](https://developers.ashbyhq.com/docs/public-job-posting-api), [SmartRecruiters Posting API](https://developers.smartrecruiters.com/reference/v1listpostings), [Workable public accounts](https://help.workable.com/hc/en-us/articles/115012771647-Using-the-Workable-API-to-create-a-careers-page) | Documented public posting or careers-page access. Observe the provider's and employer's terms, limits and publication scope. The Workable adapter calls the widget endpoint. API access is not a licence to repackage job descriptions. |
| Workday, Oracle, Google Careers, Amazon Jobs and official employer sites | Provider-specific career listings and link-outs in the existing directory. Employer and platform terms and robots rules apply. Keep listings and apply links within their permitted use. |
| Optional Brave Search, Tavily, Google OAuth/Gmail, Stripe, Sentry and ntfy | Service terms apply separately. [Brave](https://brave.com/search/api/terms/), [Tavily](https://www.tavily.com/terms), [Google API Services](https://developers.google.com/terms/api-services-user-data-policy), [Stripe](https://stripe.com/legal), [Sentry](https://sentry.io/terms/), [ntfy](https://ntfy.sh/terms/). No service or API access is granted by this repository. |
| Optional Ollama and embedding models | [Ollama software is MIT](https://github.com/ollama/ollama/blob/main/LICENSE). Check the chosen model's distinct licence. Weights are kept outside Git. |
| Learning reference links | Reference links to Python, PostgreSQL, Pro Git, MDN, React, Docker, TypeScript, Kubernetes, PyTorch, Microsoft Learn and MathWorks. Each publication keeps its own terms. |
| DM Sans, Instrument Serif, Jersey 10 | SIL Open Font License 1.1. The pilot includes [DM Sans](../pilot/static/fonts/DM-Sans-OFL.txt) and [Instrument Serif](../pilot/static/fonts/Instrument-Serif-OFL.txt) notices. Fontsource package metadata covers the frontend fonts. |

## Runtime and tooling

PostgreSQL uses the PostgreSQL License. SQLite is public domain. CPython and Node.js use the PSF licence and MIT respectively, with bundled third-party notices. Debian-based container images contain independently licensed OS packages. Docker Compose and Playwright are Apache-2.0. Checkout, Setup Python, Setup Node, Upload Pages Artifact and Deploy Pages use MIT. Gitleaks is MIT. Optional Poppler and Tesseract use GPL-2.0-or-later and Apache-2.0 respectively. GitHub Actions and Pages are governed by GitHub service terms.

### Python

Direct requirements are pinned in the [base](../requirements.txt), [API](../api/requirements.txt), [test](../requirements-test.txt), [OCR](../requirements-ocr.txt) and [embedding](../requirements-embeddings.txt) manifests. Python transitive resolution varies by environment. The snapshot below records a fresh Python 3.12 local test install with Gunicorn. Optional packages and separate CI tools are listed afterward.

- **Apache-2.0** — asyncpg 0.32.0, coverage 7.18.0, opentelemetry-api 1.46.1, python-multipart 0.0.34
- **Apache-2.0 OR BSD-2-Clause** — packaging 26.4
- **Apache-2.0 OR BSD-3-Clause** — cryptography 51.0.1
- **BSD License** — itsdangerous 2.2.0, Jinja2 3.1.6
- **BSD-2-Clause** — Pygments 2.21.0
- **BSD-3-Clause** — click 8.5.1, Flask 3.1.3, httpcore 1.0.9, httpx 0.29.0, idna 3.22, lxml 6.2.1, MarkupSafe 3.0.4, pycparser 3.12, pypdf 7.3.1, reportlab 5.1.3, starlette 1.10.0, uvicorn 0.56.0, Werkzeug 3.1.9
- **LGPL-3.0-only** — psycopg 3.3.10, psycopg-binary 3.3.10, psycopg-pool 3.3.4
- **MIT** — alembic 1.20.1, annotated-doc 0.0.7, annotated-types 0.8.0, anyio 4.16.0, charset-normalizer 3.5.3, fastapi 0.168.0, gunicorn 27.0.1, iniconfig 2.3.1, Mako 1.4.3, pydantic 2.14.4, pydantic_core 2.50.5, pytest 9.2.0, sentry-sdk 3.1.0, SQLAlchemy 2.1.10, typing-inspection 0.4.5, urllib3 2.8.1
- **MIT AND PSF-2.0** — greenlet 3.5.6
- **MIT License** — blinker 1.9.0, h11 0.16.0, pluggy 1.7.0, python-docx 1.2.0
- **MIT-0** — cffi 2.1.1
- **MIT-CMU** — pillow 13.0.0
- **Mozilla Public License 2.0 (MPL 2.0)** — certifi 2026.11.20
- **PSF-2.0** — typing_extensions 4.16.0

Other declared Python tools and optional packages: pip-audit and Locust (Apache-2.0 and MIT respectively), Ruff and mypy (MIT), Sentence Transformers and NumPy (Apache-2.0 and BSD-3-Clause respectively), tesserocr (MIT) and pypdfium2 (Apache-2.0 or BSD-3-Clause, with separate PDFium third-party notices). Separate dependency trees for optional packages are resolved from their manifests when installed.

### JavaScript lockfile inventory

These are the package names and versions in [frontend/package-lock.json](../frontend/package-lock.json), grouped by their recorded licence. The lockfile includes OS-specific packages and development tooling.

#### 0BSD

- `tslib@2.8.1`
- `tslib@2.9.1`

#### Apache-2.0 AND LGPL-3.0-or-later AND MIT

- `@img/sharp-wasm32@0.35.6`

#### Apache-2.0 AND LGPL-3.0-or-later

- `@img/sharp-win32-arm64@0.35.6`
- `@img/sharp-win32-ia32@0.35.6`
- `@img/sharp-win32-x64@0.35.6`

#### Apache-2.0

- `@eslint/config-array@0.23.7`
- `@eslint/config-helpers@0.7.0`
- `@eslint/core@1.2.1`
- `@eslint/object-schema@3.0.5`
- `@eslint/plugin-kit@0.7.3`
- `@humanfs/core@0.19.2`
- `@humanfs/node@0.16.8`
- `@humanfs/types@0.15.0`
- `@humanwhocodes/module-importer@1.0.1`
- `@humanwhocodes/retry@0.4.3`
- `@img/sharp-darwin-arm64@0.35.6`
- `@img/sharp-darwin-x64@0.35.6`
- `@img/sharp-freebsd-wasm32@0.35.6`
- `@img/sharp-linux-arm64@0.35.6`
- `@img/sharp-linux-arm@0.35.6`
- `@img/sharp-linux-ppc64@0.35.6`
- `@img/sharp-linux-riscv64@0.35.6`
- `@img/sharp-linux-s390x@0.35.6`
- `@img/sharp-linux-x64@0.35.6`
- `@img/sharp-linuxmusl-arm64@0.35.6`
- `@img/sharp-linuxmusl-x64@0.35.6`
- `@img/sharp-webcontainers-wasm32@0.35.6`
- `@playwright/test@1.66.0`
- `@swc/helpers@0.5.24`
- `aria-query@5.3.2`
- `axobject-query@4.1.0`
- `baseline-browser-mapping@2.11.42`
- `detect-libc@2.1.2`
- `doctrine@2.1.0`
- `eslint-visitor-keys@3.4.3`
- `eslint-visitor-keys@5.0.1`
- `playwright-core@1.66.0`
- `playwright@1.66.0`
- `sharp@0.35.6`
- `typescript@5.9.3`

#### BSD-2-Clause

- `damerau-levenshtein@1.0.8`
- `eslint-scope@9.1.3`
- `espree@11.2.0`
- `estraverse@5.3.0`
- `esutils@2.0.3`
- `uri-js@4.4.1`

#### BSD-3-Clause

- `esquery@1.7.0`
- `source-map-js@1.3.0`

#### BlueOak-1.0.0

- `@isaacs/nonrecursive-glob-match@1.1.0`
- `graceful-fs@4.2.12`
- `minimatch@11.0.12`

#### CC-BY-4.0

- `caniuse-lite@1.0.30001830`

#### CC0-1.0

- `language-subtag-registry@0.3.23`

#### ISC

- `electron-to-chromium@1.5.506`
- `eslint-import-resolver-typescript@3.10.1`
- `fastq@1.20.3`
- `flatted@3.6.1`
- `glob-parent@5.1.2`
- `glob-parent@6.0.2`
- `isexe@2.0.0`
- `lru-cache@5.1.1`
- `lucide-react@0.577.0`
- `minimatch@3.1.5`
- `picocolors@1.1.1`
- `semver@6.3.2`
- `semver@7.8.6`
- `which@2.0.2`
- `yallist@3.1.1`

#### LGPL-3.0-or-later

- `@img/sharp-libvips-darwin-arm64@1.3.5`
- `@img/sharp-libvips-darwin-x64@1.3.5`
- `@img/sharp-libvips-linux-arm64@1.3.5`
- `@img/sharp-libvips-linux-arm@1.3.5`
- `@img/sharp-libvips-linux-ppc64@1.3.5`
- `@img/sharp-libvips-linux-riscv64@1.3.5`
- `@img/sharp-libvips-linux-s390x@1.3.5`
- `@img/sharp-libvips-linux-x64@1.3.5`
- `@img/sharp-libvips-linuxmusl-arm64@1.3.5`
- `@img/sharp-libvips-linuxmusl-x64@1.3.5`

#### MIT

- `@alloc/quick-lru@5.3.0`
- `@babel/code-frame@7.29.17`
- `@babel/compat-data@7.29.17`
- `@babel/core@7.29.19`
- `@babel/generator@7.29.19`
- `@babel/helper-compilation-targets@7.29.17`
- `@babel/helper-globals@7.29.17`
- `@babel/helper-module-imports@7.29.17`
- `@babel/helper-module-transforms@7.29.17`
- `@babel/helper-string-parser@7.29.17`
- `@babel/helper-validator-identifier@7.29.17`
- `@babel/helper-validator-option@7.29.17`
- `@babel/helpers@7.29.19`
- `@babel/parser@7.29.19`
- `@babel/template@7.29.17`
- `@babel/traverse@7.29.18`
- `@babel/types@7.29.18`
- `@cacheable/memory@2.2.0`
- `@cacheable/utils@2.5.0`
- `@emnapi/core@1.11.3`
- `@emnapi/runtime@1.11.3`
- `@emnapi/wasi-threads@1.2.3`
- `@eslint-community/eslint-utils@4.10.1`
- `@eslint-community/eslint-utils@4.9.1`
- `@eslint-community/regexpp@4.12.4`
- `@img/colour@1.1.0`
- `@jridgewell/gen-mapping@0.3.13`
- `@jridgewell/remapping@2.3.5`
- `@jridgewell/resolve-uri@3.1.3`
- `@jridgewell/sourcemap-codec@1.6.0`
- `@jridgewell/trace-mapping@0.3.31`
- `@keyv/bigmap@1.3.1`
- `@keyv/serialize@1.1.1`
- `@napi-rs/wasm-runtime@1.2.2`
- `@next/env@16.5.1`
- `@next/eslint-plugin-next@16.5.1`
- `@next/safe-image-optimization-darwin-arm64@0.0.5`
- `@next/safe-image-optimization-darwin-x64@0.0.5`
- `@next/safe-image-optimization-freebsd-wasm@0.0.5`
- `@next/safe-image-optimization-linux-arm64-gnu@0.0.5`
- `@next/safe-image-optimization-linux-arm64-musl@0.0.5`
- `@next/safe-image-optimization-linux-riscv64-gnu@0.0.5`
- `@next/safe-image-optimization-linux-x64-gnu@0.0.5`
- `@next/safe-image-optimization-linux-x64-musl@0.0.5`
- `@next/safe-image-optimization-webcontainers-wasm@0.0.5`
- `@next/safe-image-optimization-win32-arm64-msvc@0.0.5`
- `@next/safe-image-optimization-win32-x64-msvc@0.0.5`
- `@next/safe-image-optimization@0.0.5`
- `@next/swc-darwin-arm64@16.5.1`
- `@next/swc-darwin-x64@16.5.1`
- `@next/swc-linux-arm64-gnu@16.5.1`
- `@next/swc-linux-arm64-musl@16.5.1`
- `@next/swc-linux-x64-gnu@16.5.1`
- `@next/swc-linux-x64-musl@16.5.1`
- `@next/swc-win32-arm64-msvc@16.5.1`
- `@next/swc-win32-x64-msvc@16.5.1`
- `@nodelib/fs.scandir@2.1.5`
- `@nodelib/fs.stat@2.0.5`
- `@nodelib/fs.walk@1.2.8`
- `@nolyfill/is-core-module@1.0.39`
- `@rtsao/scc@1.1.0`
- `@tailwindcss/node@4.3.5`
- `@tailwindcss/oxide-android-arm64@4.3.5`
- `@tailwindcss/oxide-darwin-arm64@4.3.5`
- `@tailwindcss/oxide-darwin-x64@4.3.5`
- `@tailwindcss/oxide-freebsd-x64@4.3.5`
- `@tailwindcss/oxide-linux-arm-gnueabihf@4.3.5`
- `@tailwindcss/oxide-linux-arm64-gnu@4.3.5`
- `@tailwindcss/oxide-linux-arm64-musl@4.3.5`
- `@tailwindcss/oxide-linux-x64-gnu@4.3.5`
- `@tailwindcss/oxide-linux-x64-musl@4.3.5`
- `@tailwindcss/oxide-wasm32-wasi@4.3.5`
- `@tailwindcss/oxide-win32-arm64-msvc@4.3.5`
- `@tailwindcss/oxide-win32-x64-msvc@4.3.5`
- `@tailwindcss/oxide@4.3.5`
- `@tailwindcss/postcss@4.3.5`
- `@tybys/wasm-util@0.10.3`
- `@types/estree@1.0.11`
- `@types/json-schema@7.0.15`
- `@types/json5@0.0.29`
- `@types/node@26.6.11`
- `@types/react-dom@19.3.0`
- `@types/react@19.3.3`
- `@typescript-eslint/eslint-plugin@8.75.0`
- `@typescript-eslint/parser@8.75.0`
- `@typescript-eslint/project-service@8.75.0`
- `@typescript-eslint/scope-manager@8.75.0`
- `@typescript-eslint/tsconfig-utils@8.75.0`
- `@typescript-eslint/type-utils@8.75.0`
- `@typescript-eslint/types@8.75.0`
- `@typescript-eslint/typescript-estree@8.75.0`
- `@typescript-eslint/utils@8.75.0`
- `@typescript-eslint/visitor-keys@8.75.0`
- `@unrs/resolver-binding-android-arm-eabi@1.13.0`
- `@unrs/resolver-binding-android-arm64@1.13.0`
- `@unrs/resolver-binding-darwin-arm64@1.13.0`
- `@unrs/resolver-binding-darwin-x64@1.13.0`
- `@unrs/resolver-binding-freebsd-x64@1.13.0`
- `@unrs/resolver-binding-linux-arm-gnueabihf@1.13.0`
- `@unrs/resolver-binding-linux-arm-musleabihf@1.13.0`
- `@unrs/resolver-binding-linux-arm64-gnu@1.13.0`
- `@unrs/resolver-binding-linux-arm64-musl@1.13.0`
- `@unrs/resolver-binding-linux-loong64-gnu@1.13.0`
- `@unrs/resolver-binding-linux-loong64-musl@1.13.0`
- `@unrs/resolver-binding-linux-ppc64-gnu@1.13.0`
- `@unrs/resolver-binding-linux-riscv64-gnu@1.13.0`
- `@unrs/resolver-binding-linux-riscv64-musl@1.13.0`
- `@unrs/resolver-binding-linux-s390x-gnu@1.13.0`
- `@unrs/resolver-binding-linux-x64-gnu@1.13.0`
- `@unrs/resolver-binding-linux-x64-musl@1.13.0`
- `@unrs/resolver-binding-openharmony-arm64@1.13.0`
- `@unrs/resolver-binding-win32-arm64-msvc@1.13.0`
- `@unrs/resolver-binding-win32-ia32-msvc@1.13.0`
- `@unrs/resolver-binding-win32-x64-msvc@1.13.0`
- `acorn-jsx@5.3.2`
- `acorn@8.19.2`
- `ajv@6.15.0`
- `array-buffer-byte-length@1.0.2`
- `array-includes@3.2.1`
- `array.prototype.findlast@1.2.5`
- `array.prototype.findlastindex@1.2.6`
- `array.prototype.flat@1.3.3`
- `array.prototype.flatmap@1.3.3`
- `array.prototype.tosorted@1.1.4`
- `arraybuffer.prototype.slice@1.0.4`
- `ast-types-flow@0.0.8`
- `async-function@1.0.0`
- `available-typed-arrays@1.0.7`
- `balanced-match@1.0.2`
- `balanced-match@4.0.4`
- `brace-expansion@1.1.22`
- `brace-expansion@5.1.4`
- `braces@3.0.3`
- `browserslist@4.29.6`
- `cacheable@2.5.0`
- `call-bind-apply-helpers@1.0.2`
- `call-bind@1.0.9`
- `call-bound@1.0.4`
- `client-only@0.0.1`
- `concat-map@0.0.1`
- `convert-source-map@2.0.0`
- `cross-spawn@7.1.2`
- `csstype@3.2.4`
- `data-view-buffer@1.0.2`
- `data-view-byte-length@1.0.2`
- `data-view-byte-offset@1.0.1`
- `debug@3.2.7`
- `debug@4.4.3`
- `deep-is@0.1.4`
- `define-data-property@1.1.4`
- `define-properties@1.2.1`
- `dunder-proto@1.0.1`
- `emoji-regex@9.2.2`
- `enhanced-resolve@5.27.2`
- `es-abstract-get@1.0.0`
- `es-abstract@1.24.2`
- `es-define-property@1.0.1`
- `es-errors@1.3.0`
- `es-iterator-helpers@1.4.0`
- `es-object-atoms@1.1.2`
- `es-set-tostringtag@2.1.0`
- `es-shim-unscopables@1.1.0`
- `es-to-primitive@1.3.4`
- `escalade@3.2.0`
- `escape-string-regexp@4.0.0`
- `eslint-config-next@16.5.1`
- `eslint-import-resolver-node@0.3.10`
- `eslint-module-utils@2.14.0`
- `eslint-plugin-import@2.32.0`
- `eslint-plugin-jsx-a11y@6.10.2`
- `eslint-plugin-react-hooks@7.1.1`
- `eslint-plugin-react@7.37.5`
- `eslint@10.17.0`
- `fast-deep-equal@3.1.3`
- `fast-glob@3.3.1`
- `fast-json-stable-stringify@2.1.0`
- `fast-levenshtein@2.0.6`
- `fdir@6.5.0`
- `file-entry-cache@11.1.5`
- `fill-range@7.1.1`
- `find-up@5.0.0`
- `flat-cache@6.1.23`
- `for-each@0.3.5`
- `function-bind@1.1.2`
- `function.prototype.name@1.2.0`
- `functions-have-names@1.2.3`
- `generator-function@2.0.1`
- `gensync@1.0.0-beta.2`
- `get-intrinsic@1.3.0`
- `get-proto@1.0.1`
- `get-symbol-description@1.1.0`
- `get-tsconfig@4.14.7`
- `globals@16.4.0`
- `globalthis@1.0.4`
- `gopd@1.2.0`
- `has-bigints@1.1.0`
- `has-property-descriptors@1.0.2`
- `has-proto@1.2.0`
- `has-symbols@1.1.0`
- `has-tostringtag@1.0.2`
- `hashery@1.5.1`
- `hasown@2.0.4`
- `hermes-estree@0.25.1`
- `hermes-parser@0.25.1`
- `hookified@1.15.1`
- `hookified@2.2.0`
- `ignore@5.3.2`
- `ignore@7.0.17`
- `imurmurhash@0.1.4`
- `internal-slot@1.1.0`
- `is-array-buffer@3.0.5`
- `is-async-function@2.1.1`
- `is-bigint@1.1.0`
- `is-boolean-object@1.2.2`
- `is-bun-module@2.0.0`
- `is-callable@1.2.7`
- `is-core-module@2.18.0`
- `is-data-view@1.0.2`
- `is-date-object@1.1.0`
- `is-document.all@1.0.0`
- `is-extglob@2.1.1`
- `is-finalizationregistry@1.1.1`
- `is-generator-function@1.1.2`
- `is-glob@4.0.3`
- `is-map@2.0.3`
- `is-negative-zero@2.0.3`
- `is-number-object@1.1.1`
- `is-number@7.0.0`
- `is-regex@1.2.1`
- `is-set@2.0.3`
- `is-shared-array-buffer@1.0.4`
- `is-string@1.1.1`
- `is-symbol@1.1.1`
- `is-typed-array@1.1.15`
- `is-weakmap@2.0.2`
- `is-weakref@1.1.1`
- `is-weakset@2.0.4`
- `isarray@2.0.5`
- `iterator.prototype@1.1.5`
- `jiti@2.7.0`
- `js-tokens@4.0.0`
- `jsesc@3.1.0`
- `json-schema-traverse@0.4.1`
- `json-stable-stringify-without-jsonify@1.0.1`
- `json5@1.0.2`
- `json5@2.2.3`
- `jsx-ast-utils@3.3.5`
- `keyv@5.6.0`
- `language-tags@1.0.9`
- `levn@0.4.1`
- `locate-path@6.0.0`
- `loose-envify@1.4.0`
- `magic-string@1.4.5`
- `math-intrinsics@1.1.0`
- `merge2@1.4.1`
- `micromatch@4.0.8`
- `minimist@1.2.8`
- `ms@2.1.3`
- `nanoid@3.3.20`
- `napi-postinstall@0.3.8`
- `natural-compare@1.4.0`
- `next@16.5.1`
- `node-exports-info@1.6.2`
- `node-releases@2.0.69`
- `object-assign@4.1.1`
- `object-inspect@1.14.0`
- `object-keys@1.1.1`
- `object.assign@4.1.7`
- `object.entries@1.1.9`
- `object.fromentries@2.0.8`
- `object.groupby@1.0.3`
- `object.values@1.2.1`
- `optionator@0.9.4`
- `own-keys@1.0.2`
- `p-limit@3.1.0`
- `p-locate@5.0.0`
- `path-exists@4.0.0`
- `path-key@3.1.1`
- `path-parse@1.0.7`
- `picomatch@2.3.2`
- `picomatch@4.0.7`
- `possible-typed-array-names@1.1.0`
- `postcss@8.5.23`
- `postcss@8.5.34`
- `prelude-ls@1.2.1`
- `prop-types@15.8.1`
- `punycode@2.3.1`
- `qified@0.10.1`
- `queue-microtask@1.2.3`
- `react-dom@19.3.1`
- `react-is@16.13.1`
- `react@19.3.1`
- `reflect.getprototypeof@1.0.10`
- `regexp.prototype.flags@1.5.4`
- `resolve-pkg-maps@1.0.0`
- `resolve@2.0.0-next.7`
- `reusify@1.1.0`
- `run-parallel@1.2.0`
- `safe-array-concat@1.1.4`
- `safe-push-apply@1.0.0`
- `safe-regex-test@1.1.0`
- `scheduler@0.28.0`
- `set-function-length@1.2.2`
- `set-function-name@2.0.2`
- `set-proto@1.0.0`
- `shebang-command@2.0.0`
- `shebang-regex@3.0.0`
- `side-channel-list@1.0.1`
- `side-channel-map@1.0.1`
- `side-channel-weakmap@1.0.2`
- `side-channel@1.1.1`
- `stable-hash@0.0.5`
- `stop-iteration-iterator@1.1.0`
- `string.prototype.includes@2.0.1`
- `string.prototype.matchall@4.1.0`
- `string.prototype.repeat@1.0.0`
- `string.prototype.trim@1.2.11`
- `string.prototype.trimend@1.0.10`
- `string.prototype.trimstart@1.0.8`
- `strip-bom@3.0.0`
- `styled-jsx@5.1.6`
- `supports-preserve-symlinks-flag@1.0.0`
- `tailwindcss@4.3.5`
- `tapable@2.3.6`
- `tinyglobby@0.2.17`
- `to-regex-range@5.0.1`
- `ts-api-utils@2.5.0`
- `tsconfig-paths@3.15.0`
- `type-check@0.4.0`
- `typed-array-buffer@1.0.3`
- `typed-array-byte-length@1.0.3`
- `typed-array-byte-offset@1.0.5`
- `typed-array-length@1.0.8`
- `typescript-eslint@8.75.0`
- `unbox-primitive@1.1.0`
- `undici-types@8.9.0`
- `unrs-resolver@1.13.0`
- `update-browserslist-db@1.4.0`
- `which-boxed-primitive@1.1.1`
- `which-builtin-type@1.2.1`
- `which-collection@1.0.2`
- `which-typed-array@1.1.24`
- `word-wrap@1.2.5`
- `yocto-queue@0.1.0`
- `zod-validation-error@4.0.2`
- `zod@4.6.7`

#### MPL-2.0

- `@axe-core/playwright@4.14.1`
- `axe-core@4.14.1`
- `lightningcss-android-arm64@1.33.0`
- `lightningcss-darwin-arm64@1.33.0`
- `lightningcss-darwin-x64@1.33.0`
- `lightningcss-freebsd-x64@1.33.0`
- `lightningcss-linux-arm-gnueabihf@1.33.0`
- `lightningcss-linux-arm64-gnu@1.33.0`
- `lightningcss-linux-arm64-musl@1.33.0`
- `lightningcss-linux-x64-gnu@1.33.0`
- `lightningcss-linux-x64-musl@1.33.0`
- `lightningcss-win32-arm64-msvc@1.33.0`
- `lightningcss-win32-x64-msvc@1.33.0`
- `lightningcss@1.33.0`

#### OFL-1.1

- `@fontsource-variable/dm-sans@5.3.1`
- `@fontsource/jersey-10@5.3.1`
