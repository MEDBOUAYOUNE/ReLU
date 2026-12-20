export type Cell = string | number | boolean | null;

/** Where an answer comes from: a passage of a document, or rows of the HR database. */
export type Source =
  | { kind: "document"; document: string; section?: string; excerpt?: string }
  | { kind: "database"; sql: string; columns?: string[]; rows?: Cell[][] };   // no rows after a reload: they are not stored
