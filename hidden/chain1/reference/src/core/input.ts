// Reading the fields of a command's input. Each helper raises `invalid_input` with the field's name.

import { invalid } from "./errors.ts";

export type Input = Record<string, unknown>;

export function asObject(value: unknown): Input {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw invalid("input must be a JSON object");
  return value as Input;
}

export function text(input: Input, field: string): string {
  const value = input[field];
  if (typeof value !== "string" || value.trim() === "") throw invalid(`${field} must be a string that is not empty`);
  return value;
}

export function optionalText(input: Input, field: string): string | null {
  return input[field] === undefined || input[field] === null ? null : text(input, field);
}

export function id(input: Input, field: string): string {
  const value = input[field];
  if (typeof value !== "string" || value === "") throw invalid(`${field} must be an id`);
  return value;
}

export function wholeNumber(value: unknown, field: string, min: number, max = Number.MAX_SAFE_INTEGER): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) {
    throw invalid(`${field} must be a whole number of at least ${min}`);
  }
  return value;
}

export function date(value: unknown, field: string): string {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) throw invalid(`${field} must be a date as YYYY-MM-DD`);
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) {
    throw invalid(`${field} is not a real calendar date`);
  }
  return value;
}

export function flag(input: Input, field: string): boolean | null {
  const value = input[field];
  if (value === undefined) return null;
  if (typeof value !== "boolean") throw invalid(`${field} must be true or false`);
  return value;
}

/** Exactly one of `person` or `project`, or neither when `allowNone`. */
export function target(input: Input, allowNone = false): { person: string | null; project: string | null } {
  const hasPerson = input.person !== undefined && input.person !== null;
  const hasProject = input.project !== undefined && input.project !== null;
  if (hasPerson && hasProject) throw invalid("name a person or a project, not both");
  if (!hasPerson && !hasProject) {
    if (allowNone) return { person: null, project: null };
    throw invalid("name a person or a project");
  }
  return { person: hasPerson ? id(input, "person") : null, project: hasProject ? id(input, "project") : null };
}
