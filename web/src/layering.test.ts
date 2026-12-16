import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

/**
 * Enforces the layer rules described in `web/CLAUDE.md` across every non-test source
 * file. Reads `src/` off the filesystem -- a file added later is covered without being
 * listed. Test files are excluded: a test legitimately mocks `api/client` (`vi.mock`),
 * and a `queryFn` in a fixture is not a layering breach.
 */

const SRC = dirname(fileURLToPath(import.meta.url));

const allFiles = (readdirSync(SRC, { recursive: true }) as string[])
  .filter((name) => /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name))
  .map((name) => join(SRC, name));

/** Relative path from `src/`, forward-slash normalised, for readable failure messages. */
function rel(filePath: string): string {
  return relative(SRC, filePath).split("\\").join("/");
}

/** True when `filePath` is inside `src/<section>/` (not deeper subdirectories of section). */
function inSection(filePath: string, section: string): boolean {
  return rel(filePath).startsWith(section + "/");
}

/**
 * Key in MAY_NOT_IMPORT for a given rel path.
 *
 * Top-level src/ files (main.tsx, App.tsx, …) have no section directory; they map to "."
 * so MAY_NOT_IMPORT["."] can hold their restrictions without a per-file row.
 */
function sectionKeyOf(relPath: string): string {
  const parts = relPath.split("/");
  return parts.length === 1 ? "." : parts[0];
}

/**
 * Forbidden import targets per source section, mirroring `web/CLAUDE.md`'s layer rule.
 * `api/client` is deliberately not a target here -- rule 1 already covers every file
 * outside `hooks/` and `api/`, more strictly, so a duplicate clause could never fire on
 * its own.
 *
 * A new directory added without a row here fails the "every top-level directory has a row"
 * check below rather than going unruled -- an empty row is still a row, so a directory with
 * nothing to forbid says so on purpose. A pure section's row arrives with it.
 */
const MAY_NOT_IMPORT: Record<string, readonly string[]> = {
  // Top-level src/ files (main.tsx, App.tsx, …) pass context down to routes/ only;
  // they may not reach into sub-layers directly.
  ".": ["hooks", "api", "components", "lib"],
  api: ["hooks", "routes", "components"],
  hooks: ["routes", "components"],
  // Props in, so the route fetches: a component reaches neither the hooks nor the routes.
  components: ["hooks", "routes"],
  // Pure: formatting and parsing that import no runtime value from the layers above it.
  lib: ["hooks", "routes", "components"],
  routes: [],
};

/** The module specifier of an import line: `from "x"`, `import("x")` or a bare `import "x"`. */
const IMPORT_SPECIFIER = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)['"]([^'"]+)['"]/;

type LayerRule = {
  name: string;
  applies: (filePath: string) => boolean;
  title: (relPath: string) => string;
  offends: (src: string, filePath: string) => string[];
};

const RULES: LayerRule[] = [
  {
    name: "layer rule 1: api/client is only imported by hooks/ and api/",
    applies: (fp) => !inSection(fp, "hooks") && !inSection(fp, "api"),
    title: (r) => `${r} does not import api/client`,
    // allowImportingTsExtensions is on, so "../api/client.ts" is valid TypeScript.
    // moduleResolution: bundler also resolves "../api/client.js" to client.ts, so strip
    // any extension from the specifier before testing rather than enumerate extensions.
    offends: (src, _fp) =>
      src.split("\n").filter((line) => {
        const m = line.match(IMPORT_SPECIFIER);
        if (!m) return false;
        return /\/api\/client$/.test(m[1].replace(/\.(tsx?|js)$/, ""));
      }),
  },
  {
    name: "layer rule 2: queryFn is only declared inside hooks/ and api/",
    applies: (fp) => !inSection(fp, "hooks") && !inSection(fp, "api"),
    title: (r) => `${r} does not declare queryFn`,
    // A queryFn: outside hooks/ or api/ means a route calls the API directly -- the cache
    // key is then undiscoverable from any hook that would invalidate it.
    offends: (src, _fp) => {
      const uncommented = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*/g, "");
      return uncommented.split("\n").filter((line) => /queryFn\s*:/.test(line));
    },
  },
  {
    name: "layer rule 3: a section imports only where MAY_NOT_IMPORT allows",
    applies: (fp) => (MAY_NOT_IMPORT[sectionKeyOf(rel(fp))] ?? []).length > 0,
    title: (r) => `${r} does not import from ${MAY_NOT_IMPORT[sectionKeyOf(r)].join(", ")}`,
    offends: (src, fp) => {
      const targets = MAY_NOT_IMPORT[sectionKeyOf(rel(fp))] ?? [];
      return src.split("\n").filter((line) => {
        const specifier = line.match(IMPORT_SPECIFIER)?.[1] ?? "";
        return targets.some((target) => specifier.includes(`/${target}/`));
      });
    },
  },
  {
    // A route module is an entry point; exporting helpers or types from it makes the layer
    // boundary invisible to readers and importers alike. Counts every top-level `export`
    // statement -- named, default, type, re-export -- not a fixed keyword list, so a form
    // like `export { helper }` or `export default` cannot slip past uncounted.
    name: "layer rule 4: a route module has at most one export",
    applies: (fp) => inSection(fp, "routes"),
    title: (r) => `${r} has at most one export`,
    offends: (src, _fp) => {
      const uncommented = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*/g, "");
      const exports = uncommented.split("\n").filter((line) => /^export\b/.test(line));
      // Return all export lines when there is more than one, so the failure message names them.
      return exports.length > 1 ? exports : [];
    },
  },
];

describe("src/ has files to check", () => {
  it("finds a file in every directory a shallow listing finds", () => {
    // Without this, the rule loops pass vacuously if the recursive walk is ever broken; it
    // never needs raising, because it compares the walk with a second, independent listing.
    const dirs = readdirSync(SRC, { withFileTypes: true }).filter((entry) => entry.isDirectory());
    expect(dirs.length).toBeGreaterThan(0);
    for (const dir of dirs) {
      expect(allFiles.some((fp) => inSection(fp, dir.name)), dir.name).toBe(true);
    }
  });

  it("gives every top-level directory a row in MAY_NOT_IMPORT", () => {
    // A directory `MAY_NOT_IMPORT` does not list is silently unruled in both directions:
    // nothing says what it may import, and nothing says whether it may be imported. Reads
    // `src/` off the filesystem, so a directory added later fails here rather than going
    // unruled -- an empty row is still a row, so a directory with nothing to forbid names
    // that on purpose instead of by omission.
    const dirs = readdirSync(SRC, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => entry.name);
    const unlisted = dirs.filter((name) => !(name in MAY_NOT_IMPORT));
    expect(unlisted).toEqual([]);
  });
});

describe("layer rule 1's api/client pattern", () => {
  // rel(fp) reads the section off the path, so a fabricated path under SRC exercises the
  // predicate without needing a file on disk for every case.
  const probe = (section: string) => `${SRC}/${section}/probe.ts`;

  it("flags a routes/ import of api/client without extension", () => {
    const offending = RULES[0].offends(
      'import { api } from "../api/client";\n',
      probe("routes"),
    );
    expect(offending).toHaveLength(1);
  });

  it("flags a routes/ import of api/client with .ts extension", () => {
    // allowImportingTsExtensions is on; the .ts spelling is valid and must be caught.
    const offending = RULES[0].offends(
      'import { api } from "../api/client.ts";\n',
      probe("routes"),
    );
    expect(offending).toHaveLength(1);
  });

  it("flags a routes/ import of api/client with .js extension", () => {
    const offending = RULES[0].offends(
      'import { api } from "../api/client.js";\n',
      probe("routes"),
    );
    expect(offending).toHaveLength(1);
  });
});

describe("layer rule 1's other import spellings", () => {
  const probe = `${SRC}/routes/probe.ts`;

  it("flags a dynamic import of api/client", () => {
    expect(RULES[0].offends('const m = await import("../api/client");\n', probe)).toHaveLength(1);
  });

  it("flags a bare import of api/client", () => {
    expect(RULES[0].offends('import "../api/client";\n', probe)).toHaveLength(1);
  });
});

describe("layer rule 3's components row", () => {
  const probe = `${SRC}/components/probe.tsx`;

  it("flags a component importing hooks/", () => {
    expect(RULES[2].offends('import { useX } from "../hooks/useX";\n', probe)).toHaveLength(1);
  });

  it("flags a dynamic import of routes/", () => {
    expect(RULES[2].offends('const m = import("../routes/X");\n', probe)).toHaveLength(1);
  });
});

describe("layer rule 3's lib row", () => {
  it("flags lib/ importing hooks/ or components/", () => {
    const probe = `${SRC}/lib/probe.ts`;
    expect(RULES[2].offends('import { useX } from "../hooks/useX";\n', probe)).toHaveLength(1);
    expect(RULES[2].offends('import { X } from "../components/X";\n', probe)).toHaveLength(1);
  });
});

describe("layer rule 3's top-level shell restriction", () => {
  const probe = `${SRC}/probe.ts`;

  it("flags a top-level file importing hooks/", () => {
    const offending = RULES[2].offends(
      'import { useHealth } from "./hooks/useHealth";\n',
      probe,
    );
    expect(offending).toHaveLength(1);
  });
});

for (const rule of RULES) {
  describe(rule.name, () => {
    for (const filePath of allFiles) {
      if (!rule.applies(filePath)) continue;
      it(rule.title(rel(filePath)), () => {
        const src = readFileSync(filePath, "utf8");
        const offending = rule.offends(src, filePath);
        expect(offending).toHaveLength(0);
      });
    }
  });
}
