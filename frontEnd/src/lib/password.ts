/** Mirrors the API password policy: 8–128 characters, with at least one letter and one number. */
export function passwordProblem(password: string): string | null {
  if (password.length < 8) return 'Usa al menos 8 caracteres.';
  if (password.length > 128) return 'Usa máximo 128 caracteres.';
  if (!/\p{L}/u.test(password) || !/\d/.test(password)) return 'Combina letras y números.';
  return null;
}

const LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz';
const DIGITS = '23456789';

/** Readable temporary password (no 0/O, 1/l/I) that always satisfies the policy, e.g. "kR7mq-Xa4Tz". */
export function generatePassword(): string {
  const random = new Uint32Array(10);
  crypto.getRandomValues(random);
  const alphabet = LETTERS + DIGITS;
  const chars = Array.from(random, (n) => alphabet[n % alphabet.length]);
  // Guarantee both classes at fixed random-looking positions.
  chars[2] = DIGITS[random[2] % DIGITS.length];
  chars[7] = DIGITS[random[7] % DIGITS.length];
  chars[0] = LETTERS[random[0] % LETTERS.length];
  chars[5] = LETTERS[random[5] % LETTERS.length];
  const body = chars.join('');
  return `${body.slice(0, 5)}-${body.slice(5)}`;
}
