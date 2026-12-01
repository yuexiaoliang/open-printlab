# Static frontend integration

The frontend has no package dependencies or bundling step. `index.html` and
`page-shell.html` are build templates. The root build writes the result into
`dist/`, adds the generated catalog, and emits complete per-record HTML pages.
`app.js` enhances the generated content. JavaScript is never required to read a
problem or protocol page.

## Template tokens

Both HTML templates accept `{{TITLE}}`, `{{DESCRIPTION}}`, `{{CANONICAL}}`, and
`{{META_EXTRA}}`. Escape title/description text for the relevant HTML context.
Canonical is a complete `<link rel="canonical" ...>` element or an empty string.
Meta-extra is trusted, build-generated metadata and JSON-LD. Do not interpolate
unescaped external strings into these HTML slots.

`page-shell.html` also accepts `{{BASE_PATH}}`: use `../../` for the generated
`problems/<id>/index.html` and `protocols/<id>/index.html` pages. Replace
`<!-- STATIC_CONTENT -->` with complete semantic article content. Suggested
classes are `.breadcrumbs`, `.article-header`, `.eyebrow`, `.article-summary`,
`.article-meta`, `.tag`, `.tag-reference`, `.evidence-banner`, `.source-list`,
`.source-meta`, `.related-links`, and `.article-actions`. Ordinary headings,
lists, paragraphs, tables, code, and blockquotes are styled automatically.

## Home page generated regions

- `<!-- STATIC_CONTENT -->`: problem cards inside `#problem-results`.
- `<!-- STATIC_PROTOCOLS -->`: protocol rows inside `#protocol-results`.
- `<!-- STATIC_EXPERIMENTS -->`: honest experiment empty state or actual records
  inside `#experiment-results`.
- `<!-- STATIC_PROBLEM_OPTIONS -->`: optional `<option>` elements for the report.
- `{{PROBLEM_COUNT}}`, `{{PROTOCOL_COUNT}}`, `{{EXPERIMENT_COUNT}}`: actual record
  counts from the Markdown knowledge library and structured experiment records. No estimates or fake measurements.

The build may render cards using this semantic structure:

```html
<article class="problem-card">
  <div class="card-meta"><span class="card-category">类别</span><span class="card-index">01</span></div>
  <h3><a href="./problems/problem-id/">问题名称</a></h3>
  <p class="card-summary">摘要</p>
  <div class="card-bottom"><div class="card-tags"><span class="tag tag-reference">参考指南</span><span class="tag">PLA</span></div></div>
</article>
```

```html
<article class="protocol-card">
  <span class="protocol-number" aria-hidden="true">P.01</span>
  <div class="protocol-copy"><h3><a href="./protocols/protocol-id/">协议名称</a></h3><p>摘要</p></div>
  <span class="tag">拟议协议</span>
</article>
```

The empty experiment state should use `.empty-experiments`, `.empty-eyebrow`,
`h3`, explanatory `p`, and a `.button.button-dark` link to `#protocols`. A record
list should link to statically available record files/pages or include real
record details. Do not retain the empty state when records are added.

## Catalog enhancement

`document.documentElement.dataset.base` locates `catalog.json`, links and
downloads. `app.js` uses only arrays returned by the catalog to derive counts,
filter categories, material choices, problem cards, protocol rows, report
options, and experiment entries. Category Chinese labels are an optional fixed
presentation dictionary; unseen categories fall back to their source label.

The query string supports `q`, `category`, and `material` for searchable links;
`problem=<id>#contribute` preselects the related problem in the report form.

`meta.repository_url` may be null; repository actions are then hidden. The root
may also replace the initially hidden `[data-repository]` links statically.
Downloads use `meta.downloads.diagnose`, `.maintain`, and optional `.source`.
Paths are relative to the site root:

```json
{"diagnose":"downloads/print-diagnose.zip","maintain":"downloads/printlab-maintain.zip","source":"downloads/open-printlab-source.zip"}
```

The form exports a `problem-report-draft` Markdown/JSON document locally; this
is deliberately separate from canonical experiment schemas. It makes no POST
request and does not persist form fields in browser storage. The only network
request made by frontend JavaScript is the static catalog GET.

## Build and review

Serve the completed `dist/` over HTTP for review. Verify the generated HTML
without JavaScript, filters, empty searches, deep links, source links, both skill
downloads, local report downloads, keyboard navigation and narrow layouts.
Do not publish template files with unexpanded tokens. Source files may be
included in a repository archive but `README.md` and `page-shell.html` need not
be copied to the public site.
