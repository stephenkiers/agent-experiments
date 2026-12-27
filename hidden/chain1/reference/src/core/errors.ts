// The one error type the engine raises on purpose. The code is part of the command contract.

export type ErrorCode = "unknown_command" | "invalid_input" | "not_found" | "conflict" | "reader_unavailable";

export class EngineError extends Error {
  code: ErrorCode;
  /** True for the one failure that leaves something stored (a receipt kept waiting). */
  keepChanges: boolean;

  constructor(code: ErrorCode, message: string, keepChanges = false) {
    super(message);
    this.code = code;
    this.keepChanges = keepChanges;
  }
}

export const invalid = (message: string) => new EngineError("invalid_input", message);
export const notFound = (message: string) => new EngineError("not_found", message);
export const conflict = (message: string) => new EngineError("conflict", message);
