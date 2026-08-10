export interface MutationAttempt<T> {
  readonly idempotencyKey: string
  readonly payload: T
}

export function createMutationAttempt<T>(payload: T, uuid: () => string = () => crypto.randomUUID()): MutationAttempt<T> {
  return Object.freeze({ idempotencyKey: uuid(), payload })
}
