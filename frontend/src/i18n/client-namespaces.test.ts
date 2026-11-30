// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The census of the namespaces the client components read (US-3850, FSO-10): the shell hands the
 * client components only the namespaces of `CLIENT_NAMESPACES`, and a text read from another one
 * would show its key on the screen, which no unit test sees — the tests of the components give them
 * the whole catalogue. The sources are read, by the parser of TypeScript.
 *
 * What is read: every module that runs in the browser — a module `"use client"`, and every module it
 * imports, a value at least, or loads by `import()`, as far as the imports go —, tests and their
 * helpers left out. A module without directive that a client module imports runs in the browser too;
 * a server component, which reads the catalogue on the server (`request.ts`), is not read.
 *
 * In it, the namespace of each reading of the catalogue:
 * - `useTranslations("ns.sub")`, `createTranslator({ namespace })`: the first segment of the
 *   namespace;
 * - a translator without namespace — `useTranslations()`, `createTranslator` without one, a
 *   parameter typed `ReturnType<typeof useTranslations>` or by an alias of it —: the first segment of
 *   each key it is called with (`t`, `t.rich`, `t.markup`, `t.raw`, `t.has`), a literal, or a
 *   template whose text before its first substitution holds a dot. A translator without namespace
 *   handed to anything else than such a call, or the list of the dependencies of a hook, fails: its
 *   keys could not be read;
 * - the catalogue itself (`useMessages()`): each namespace read from it by name; and a module that
 *   walks the catalogue by paths of its own (`problem.ts`, which calls `createTranslator` and types a
 *   `Catalogue`) has each string of its own that opens on a namespace counted.
 *
 * A key or a namespace whose first segment the source does not write fails, by its place: the
 * reading is rewritten so that it is written, without changing what it reads.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";

import ts from "typescript";
import { describe, expect, it } from "vitest";

import fr from "../../messages/fr.json";

import { CLIENT_NAMESPACES } from "./client-namespaces";

const SOURCES = join(import.meta.dirname, "..");

/** The namespaces of the reference catalogue. */
const NAMESPACES = new Set(Object.keys(fr));

/** The calls of a translator that take a key first. */
const KEYED = new Set(["rich", "markup", "raw", "has"]);

/** The hooks whose list of dependencies may name a translator. */
const HOOKS = new Set(["useMemo", "useCallback", "useEffect", "useLayoutEffect"]);

/** Every module of the front that ships: the `.ts` and `.tsx` files of `src/`, tests left out. */
function modules(): string[] {
  const helpers = join(SOURCES, "test");
  return readdirSync(SOURCES, { recursive: true, withFileTypes: true })
    .filter(
      (entry) =>
        entry.isFile() &&
        /\.tsx?$/.test(entry.name) &&
        !entry.name.endsWith(".d.ts") &&
        !entry.name.includes(".test.") &&
        !entry.parentPath.startsWith(helpers),
    )
    .map((entry) => join(entry.parentPath, entry.name));
}

const PARSED = new Map<string, ts.SourceFile>();

/** The syntax tree of a module, parsed once. */
function parsed(path: string): ts.SourceFile {
  const known = PARSED.get(path);
  if (known !== undefined) {
    return known;
  }
  const file = ts.createSourceFile(
    path,
    readFileSync(path, "utf8"),
    ts.ScriptTarget.Latest,
    true,
    path.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );
  PARSED.set(path, file);
  return file;
}

/** Whether a module opens on `"use client"`, among the directives of its prologue. */
function isClient(file: ts.SourceFile): boolean {
  for (const statement of file.statements) {
    if (!ts.isExpressionStatement(statement) || !ts.isStringLiteral(statement.expression)) {
      return false;
    }
    if (statement.expression.text === "use client") {
      return true;
    }
  }
  return false;
}

/** The module of the front a specifier names, if it names one: by `@/` or by a relative path. */
function resolved(specifier: string, from: string): string | undefined {
  let base: string;
  if (specifier.startsWith("@/")) {
    base = join(SOURCES, specifier.slice(2));
  } else if (specifier.startsWith(".")) {
    base = join(dirname(from), specifier);
  } else {
    return undefined;
  }
  return [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find(
    (path) => /\.tsx?$/.test(path) && existsSync(path) && statSync(path).isFile(),
  );
}

/** Whether a clause of an import or a re-export brings types alone. */
function typesOnly(
  clause: ts.ImportClause | ts.NamedExportBindings | undefined,
  typeOnly: boolean,
): boolean {
  if (typeOnly) {
    return true;
  }
  if (clause !== undefined && ts.isImportClause(clause)) {
    const bindings = clause.namedBindings;
    return (
      clause.name === undefined &&
      bindings !== undefined &&
      ts.isNamedImports(bindings) &&
      bindings.elements.length > 0 &&
      bindings.elements.every((element) => element.isTypeOnly)
    );
  }
  return (
    clause !== undefined &&
    ts.isNamedExports(clause) &&
    clause.elements.length > 0 &&
    clause.elements.every((element) => element.isTypeOnly)
  );
}

/** The specifiers of the modules a module brings values from: imports, re-exports, `import()`. */
function specifiers(file: ts.SourceFile): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node): void => {
    if (
      ts.isImportDeclaration(node) &&
      ts.isStringLiteral(node.moduleSpecifier) &&
      !typesOnly(node.importClause, node.importClause?.phaseModifier === ts.SyntaxKind.TypeKeyword)
    ) {
      found.push(node.moduleSpecifier.text);
    } else if (
      ts.isExportDeclaration(node) &&
      node.moduleSpecifier !== undefined &&
      ts.isStringLiteral(node.moduleSpecifier) &&
      !typesOnly(node.exportClause, node.isTypeOnly)
    ) {
      found.push(node.moduleSpecifier.text);
    } else if (
      ts.isCallExpression(node) &&
      node.expression.kind === ts.SyntaxKind.ImportKeyword &&
      node.arguments[0] !== undefined &&
      ts.isStringLiteralLike(node.arguments[0])
    ) {
      found.push(node.arguments[0].text);
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return found;
}

/** The modules that run in the browser: the client modules, and all they import. */
function clientModules(): string[] {
  const reached = new Set(modules().filter((path) => isClient(parsed(path))));
  const pending = [...reached];
  for (let path = pending.pop(); path !== undefined; path = pending.pop()) {
    for (const specifier of specifiers(parsed(path))) {
      const target = resolved(specifier, path);
      if (target !== undefined && !reached.has(target)) {
        reached.add(target);
        pending.push(target);
      }
    }
  }
  return [...reached].sort();
}

/** What the census of one module found: namespaces, and the places it could not read. */
interface Census {
  readonly namespaces: Set<string>;
  readonly unread: string[];
}

/** The node an expression stands for once its parentheses and assertions are taken off. */
function bare(node: ts.Expression): ts.Expression {
  return ts.isParenthesizedExpression(node) ||
    ts.isAsExpression(node) ||
    ts.isNonNullExpression(node)
    ? bare(node.expression)
    : node;
}

/** The first segment of a text, when the text writes it: before its first dot, or the whole. */
function segment(text: string, whole: boolean): string[] | undefined {
  const dot = text.indexOf(".");
  if (dot > 0) {
    return [text.slice(0, dot)];
  }
  return whole && text !== "" ? [text] : undefined;
}

/** The heads of both of two readings, or `undefined` when either has one not written. */
function both(
  either: readonly string[] | undefined,
  or: readonly string[] | undefined,
): string[] | undefined {
  return either === undefined || or === undefined ? undefined : [...either, ...or];
}

/**
 * The first segments a key or a namespace may have, as the source writes them; `undefined` when one
 * of them is not written. A key carried in a value is read by the type it is said to satisfy
 * (`t(fn.label satisfies NavigationFunction["label"])`), a constant by its value.
 */
function heads(node: ts.Expression): string[] | undefined {
  const key = bare(node);
  if (ts.isStringLiteralLike(key)) {
    return segment(key.text, true);
  }
  if (ts.isTemplateExpression(key)) {
    return segment(key.head.text, false);
  }
  if (ts.isConditionalExpression(key)) {
    return both(heads(key.whenTrue), heads(key.whenFalse));
  }
  if (
    ts.isBinaryExpression(key) &&
    (key.operatorToken.kind === ts.SyntaxKind.QuestionQuestionToken ||
      key.operatorToken.kind === ts.SyntaxKind.BarBarToken)
  ) {
    return both(heads(key.left), heads(key.right));
  }
  if (ts.isSatisfiesExpression(key)) {
    return typeHeads(key.type);
  }
  return ts.isIdentifier(key) ? constantHeads(key) : undefined;
}

/** The heads of a name bound to a constant written in the source. */
function constantHeads(name: ts.Identifier): string[] | undefined {
  const declaration = declarationOf(name);
  return declaration !== undefined &&
    ts.isVariableDeclaration(declaration) &&
    (declaration.parent.flags & ts.NodeFlags.Const) !== 0 &&
    declaration.initializer !== undefined
    ? heads(declaration.initializer)
    : undefined;
}

/**
 * The declaration of a type or an interface a module names, there or in the module it imports the
 * name from.
 */
function typeDeclaration(
  name: string,
  file: ts.SourceFile,
): ts.TypeAliasDeclaration | ts.InterfaceDeclaration | undefined {
  for (const statement of file.statements) {
    if (
      (ts.isTypeAliasDeclaration(statement) || ts.isInterfaceDeclaration(statement)) &&
      statement.name.text === name
    ) {
      return statement;
    }
  }
  for (const statement of file.statements) {
    const declaration = ts.isImportDeclaration(statement)
      ? importedDeclaration(name, statement, file)
      : undefined;
    if (declaration !== undefined) {
      return declaration;
    }
  }
  return undefined;
}

/** The declaration of a type an import brings under a name, in the module it comes from. */
function importedDeclaration(
  name: string,
  statement: ts.ImportDeclaration,
  file: ts.SourceFile,
): ts.TypeAliasDeclaration | ts.InterfaceDeclaration | undefined {
  const bindings = statement.importClause?.namedBindings;
  const element =
    bindings !== undefined && ts.isNamedImports(bindings)
      ? bindings.elements.find((each) => each.name.text === name)
      : undefined;
  const from = statement.moduleSpecifier;
  const target =
    element !== undefined && ts.isStringLiteral(from)
      ? resolved(from.text, file.fileName)
      : undefined;
  return element === undefined || target === undefined
    ? undefined
    : typeDeclaration((element.propertyName ?? element.name).text, parsed(target));
}

/** The type of a property of an interface or of an object type, as declared. */
function propertyType(
  declaration: ts.TypeAliasDeclaration | ts.InterfaceDeclaration | undefined,
  property: string,
): ts.TypeNode | undefined {
  const members =
    declaration === undefined
      ? undefined
      : ts.isInterfaceDeclaration(declaration)
        ? declaration.members
        : ts.isTypeLiteralNode(declaration.type)
          ? declaration.type.members
          : undefined;
  const member = members?.find(
    (each) =>
      ts.isPropertySignature(each) && ts.isIdentifier(each.name) && each.name.text === property,
  );
  return member !== undefined && ts.isPropertySignature(member) ? member.type : undefined;
}

/** The type an indexed access names: `NavigationFunction["label"]`. */
function indexed(type: ts.IndexedAccessTypeNode): ts.TypeNode | undefined {
  const { objectType, indexType } = type;
  return ts.isTypeReferenceNode(objectType) &&
    ts.isIdentifier(objectType.typeName) &&
    ts.isLiteralTypeNode(indexType) &&
    ts.isStringLiteral(indexType.literal)
    ? propertyType(
        typeDeclaration(objectType.typeName.text, type.getSourceFile()),
        indexType.literal.text,
      )
    : undefined;
}

/** The type a reference to a type alias stands for. */
function aliased(type: ts.TypeReferenceNode): ts.TypeNode | undefined {
  const declaration =
    ts.isIdentifier(type.typeName) && type.typeArguments === undefined
      ? typeDeclaration(type.typeName.text, type.getSourceFile())
      : undefined;
  return declaration !== undefined && ts.isTypeAliasDeclaration(declaration)
    ? declaration.type
    : undefined;
}

/**
 * The first segments of the keys a type of keys holds, read from its declaration: literals,
 * templates, unions, aliases and properties of interfaces; `undefined` when one is not written. The
 * absent value (`undefined`) holds no key.
 */
function typeHeads(type: ts.TypeNode | undefined): string[] | undefined {
  if (type === undefined) {
    return undefined;
  }
  if (type.kind === ts.SyntaxKind.UndefinedKeyword) {
    return [];
  }
  if (ts.isParenthesizedTypeNode(type)) {
    return typeHeads(type.type);
  }
  if (ts.isUnionTypeNode(type)) {
    return type.types.reduce<string[] | undefined>(
      (found, each) => both(found, typeHeads(each)),
      [],
    );
  }
  if (ts.isLiteralTypeNode(type)) {
    return ts.isStringLiteral(type.literal) ? segment(type.literal.text, true) : undefined;
  }
  if (ts.isTemplateLiteralTypeNode(type)) {
    return segment(type.head.text, false);
  }
  if (ts.isIndexedAccessTypeNode(type)) {
    return typeHeads(indexed(type));
  }
  return ts.isTypeReferenceNode(type) ? typeHeads(aliased(type)) : undefined;
}

/** The name a call is made to, when it is a plain name. */
function callee(node: ts.Node): string | undefined {
  return ts.isCallExpression(node) && ts.isIdentifier(node.expression)
    ? node.expression.text
    : undefined;
}

/** Where a node sits, for a message: the module and the line. */
function place(node: ts.Node): string {
  const file = node.getSourceFile();
  const { line } = file.getLineAndCharacterOfPosition(node.getStart(file));
  return `${relative(SOURCES, file.fileName)}:${String(line + 1)}`;
}

/** The property `namespace` of the options of `createTranslator`, if written. */
function namespaceOption(call: ts.CallExpression): ts.Expression | undefined {
  const options = call.arguments[0];
  if (options === undefined || !ts.isObjectLiteralExpression(bare(options))) {
    return undefined;
  }
  const property = (bare(options) as ts.ObjectLiteralExpression).properties.find(
    (each) =>
      ts.isPropertyAssignment(each) && ts.isIdentifier(each.name) && each.name.text === "namespace",
  );
  return property !== undefined && ts.isPropertyAssignment(property)
    ? property.initializer
    : undefined;
}

/** The namespace a call opens a translator on: `null` for none, `undefined` when not a translator. */
function translatorNamespace(call: ts.CallExpression): ts.Expression | null | undefined {
  const name = callee(call);
  if (name === "useTranslations") {
    return call.arguments[0] ?? null;
  }
  return name === "createTranslator" ? (namespaceOption(call) ?? null) : undefined;
}

/** Whether a type is a translator without namespace: `ReturnType<typeof useTranslations>`. */
function isUnscopedType(type: ts.TypeNode | undefined, aliases: ReadonlySet<string>): boolean {
  if (type === undefined || !ts.isTypeReferenceNode(type) || !ts.isIdentifier(type.typeName)) {
    return false;
  }
  if (aliases.has(type.typeName.text)) {
    return true;
  }
  const argument = type.typeArguments?.[0];
  return (
    type.typeName.text === "ReturnType" &&
    argument !== undefined &&
    ts.isTypeQueryNode(argument) &&
    ts.isIdentifier(argument.exprName) &&
    argument.exprName.text === "useTranslations" &&
    argument.typeArguments === undefined
  );
}

/** The aliases a module declares for a translator without namespace. */
function unscopedAliases(file: ts.SourceFile): Set<string> {
  const aliases = new Set<string>();
  for (const statement of file.statements) {
    if (ts.isTypeAliasDeclaration(statement) && isUnscopedType(statement.type, aliases)) {
      aliases.add(statement.name.text);
    }
  }
  return aliases;
}

/** The declaration a name refers to, in the nearest block, function or module that declares it. */
function declarationOf(name: ts.Identifier): ts.Node | undefined {
  for (let node: ts.Node = name.parent; ; node = node.parent) {
    if (ts.isFunctionLike(node)) {
      const parameter = node.parameters.find(
        (each) => ts.isIdentifier(each.name) && each.name.text === name.text,
      );
      if (parameter !== undefined) {
        return parameter;
      }
    }
    if (ts.isBlock(node) || ts.isSourceFile(node)) {
      const declared = declaredIn(node.statements, name.text);
      if (declared !== undefined || ts.isSourceFile(node)) {
        return declared;
      }
    }
  }
}

/** The variable a list of statements declares under a name, if any. */
function declaredIn(
  statements: ts.NodeArray<ts.Statement>,
  name: string,
): ts.VariableDeclaration | undefined {
  for (const statement of statements) {
    if (ts.isVariableStatement(statement)) {
      const declaration = statement.declarationList.declarations.find(
        (each) => ts.isIdentifier(each.name) && each.name.text === name,
      );
      if (declaration !== undefined) {
        return declaration;
      }
    }
  }
  return undefined;
}

/** What a declaration binds: a translator without namespace, the catalogue, or something else. */
function bound(declaration: ts.Node | undefined, aliases: ReadonlySet<string>) {
  if (declaration === undefined) {
    return undefined;
  }
  if (ts.isParameter(declaration)) {
    return isUnscopedType(declaration.type, aliases) ? "translator" : undefined;
  }
  if (!ts.isVariableDeclaration(declaration) || declaration.initializer === undefined) {
    return undefined;
  }
  const initializer = bare(declaration.initializer);
  if (!ts.isCallExpression(initializer)) {
    return undefined;
  }
  if (callee(initializer) === "useMessages") {
    return "catalogue";
  }
  return translatorNamespace(initializer) === null ? "translator" : undefined;
}

/** Whether a name stands in the list of the dependencies of a hook. */
function isDependency(name: ts.Identifier): boolean {
  const list = name.parent;
  return (
    ts.isArrayLiteralExpression(list) &&
    callee(list.parent) !== undefined &&
    HOOKS.has(callee(list.parent) ?? "")
  );
}

/** Count the key a translator without namespace is called with at `use`, or say it is unread. */
function countKey(use: ts.Identifier, census: Census): void {
  const parent = use.parent;
  let call: ts.Node | undefined;
  if (ts.isCallExpression(parent) && parent.expression === use) {
    call = parent;
  } else if (
    ts.isPropertyAccessExpression(parent) &&
    parent.expression === use &&
    KEYED.has(parent.name.text) &&
    ts.isCallExpression(parent.parent) &&
    parent.parent.expression === parent
  ) {
    call = parent.parent;
  }
  if (call === undefined) {
    if (!isDependency(use)) {
      census.unread.push(`${place(use)}: a translator without namespace handed on`);
    }
    return;
  }
  const key = (call as ts.CallExpression).arguments[0];
  const found = key === undefined ? undefined : heads(key);
  if (found === undefined) {
    census.unread.push(`${place(call)}: a key whose namespace is not written`);
  } else {
    found.forEach((namespace) => census.namespaces.add(namespace));
  }
}

/** Count the namespace the catalogue is read by at `use`. */
function countRead(use: ts.Identifier, census: Census): void {
  const parent = use.parent;
  if (ts.isPropertyAccessExpression(parent) && parent.expression === use) {
    census.namespaces.add(parent.name.text);
  } else if (ts.isElementAccessExpression(parent) && parent.expression === use) {
    const found = heads(parent.argumentExpression);
    if (found === undefined) {
      census.unread.push(`${place(parent)}: a namespace of the catalogue that is not written`);
    } else {
      found.forEach((namespace) => census.namespaces.add(namespace));
    }
  }
}

/** Count the namespace a call opens a translator on, if it opens one with a namespace. */
function countOpening(call: ts.CallExpression, census: Census): void {
  const namespace = translatorNamespace(call);
  if (namespace === null || namespace === undefined) {
    return;
  }
  const found = heads(namespace);
  if (found === undefined) {
    census.unread.push(`${place(call)}: a namespace that is not written`);
  } else {
    found.forEach((each) => census.namespaces.add(each));
  }
}

/** Whether a module walks the catalogue by paths of its own. */
function walksCatalogue(file: ts.SourceFile): boolean {
  let walks = false;
  const visit = (node: ts.Node): void => {
    walks ||=
      callee(node) === "createTranslator" ||
      (ts.isTypeReferenceNode(node) &&
        ts.isIdentifier(node.typeName) &&
        node.typeName.text === "Catalogue");
    ts.forEachChild(node, visit);
  };
  visit(file);
  return walks;
}

/** Count each string of a module that opens on a namespace. */
function countStrings(file: ts.SourceFile, census: Census): void {
  const visit = (node: ts.Node): void => {
    if (ts.isStringLiteralLike(node) || ts.isTemplateHead(node)) {
      const head = node.text.split(".")[0] ?? "";
      if (NAMESPACES.has(head)) {
        census.namespaces.add(head);
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
}

/**
 * Whether a name refers to a binding: not the name a declaration gives, nor a property named after
 * an object (`x.t`, `{ t: … }`), nor an attribute of an element; a property written by its binding
 * alone (`{ t }`) refers to it.
 */
function isReference(name: ts.Identifier): boolean {
  const parent = name.parent;
  return (
    ts.isShorthandPropertyAssignment(parent) ||
    !(
      (parent as ts.NamedDeclaration).name === name ||
      (ts.isQualifiedName(parent) && parent.right === name)
    )
  );
}

/** The census of one module. */
function censusOf(file: ts.SourceFile): Census {
  const census: Census = { namespaces: new Set(), unread: [] };
  const aliases = unscopedAliases(file);
  const visit = (node: ts.Node): void => {
    if (ts.isCallExpression(node)) {
      countOpening(node, census);
    } else if (ts.isIdentifier(node) && isReference(node)) {
      const kind = bound(declarationOf(node), aliases);
      if (kind === "translator") {
        countKey(node, census);
      } else if (kind === "catalogue") {
        countRead(node, census);
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  if (walksCatalogue(file)) {
    countStrings(file, census);
  }
  return census;
}

describe("the namespaces of the catalogue the client components read [US-3850]", () => {
  const censuses = clientModules().map((path) => censusOf(parsed(path)));
  const used = new Set(censuses.flatMap((census) => [...census.namespaces]));

  it("finds the namespace of every reading of the catalogue in the browser", () => {
    expect(censuses.flatMap((census) => census.unread)).toEqual([]);
  });

  it("hands the client components every namespace they read, and none else", () => {
    const ordered = Object.keys(fr).filter((namespace) => used.has(namespace));
    expect([...used].filter((namespace) => !NAMESPACES.has(namespace))).toEqual([]);
    expect(CLIENT_NAMESPACES).toEqual(ordered);
  });
});

/** The census of a source written here, as if it were a module of the front. */
function censusOfSource(source: string): { namespaces: string[]; unread: string[] } {
  const path = join(SOURCES, "components", "census-sample.tsx");
  const file = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const { namespaces, unread } = censusOf(file);
  return {
    namespaces: [...namespaces].sort(),
    unread: unread.map((each) => each.split(": ")[1] ?? each),
  };
}

describe("the census of one module [US-3850]", () => {
  it.each([
    ['const t = useTranslations("grid.pages"); t("label");', ["grid"]],
    ['const t = useTranslations(); t("errors.X"); t.rich(`share.${k}`);', ["errors", "share"]],
    ['const t = useTranslations(); t(on ? "kanban.a" : "gantt.b");', ["gantt", "kanban"]],
    [
      'const NAMED = "reference.pages"; const t = useTranslations(texts satisfies "risks.pages" | undefined ?? NAMED);',
      ["reference", "risks"],
    ],
    [
      'type Key = `functions.${string}` | "breadcrumbs.x"; const t = useTranslations(); t(k satisfies Key);',
      ["breadcrumbs", "functions"],
    ],
    ["const m = useMessages(); m.errors; problemMessage(p, { messages: m });", ["errors"]],
    ["const t = useTranslations(); useMemo(() => 1, [t]);", []],
  ])("reads %s", (source, namespaces) => {
    expect(censusOfSource(source)).toEqual({ namespaces, unread: [] });
  });

  it.each([
    ["const t = useTranslations(); t(key);", "a key whose namespace is not written"],
    ["const t = useTranslations(); t(`${scope}.label`);", "a key whose namespace is not written"],
    ["const t = useTranslations(); label(t, key);", "a translator without namespace handed on"],
    ["const t = useTranslations(); const x = { t };", "a translator without namespace handed on"],
    [
      "type T = ReturnType<typeof useTranslations>; function f(t: T) { return t(key); }",
      "a key whose namespace is not written",
    ],
    ["const t = useTranslations(ns);", "a namespace that is not written"],
    ['const t = useTranslations(texts ?? "reference.pages");', "a namespace that is not written"],
    ["const m = useMessages(); m[ns];", "a namespace of the catalogue that is not written"],
  ])("fails on %s", (source, reason) => {
    expect(censusOfSource(source).unread).toEqual([reason]);
  });
});
