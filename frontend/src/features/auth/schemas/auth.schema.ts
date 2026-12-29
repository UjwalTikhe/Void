import { z } from 'zod';

// z.string().email() accepts addresses without a dotted domain (e.g. "a@b"),
// which the backend rejects, so the form needs the stricter rule.
const EMAIL_REGEX = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/;
const EMAIL_MESSAGE = 'Please enter a valid email address, like you@example.com';

const emailField = z
  .string()
  .trim()
  .regex(EMAIL_REGEX, EMAIL_MESSAGE);

export const loginSchema = z.object({
  email: emailField,
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

export type LoginFormData = z.infer<typeof loginSchema>;

export const registerSchema = z.object({
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  email: emailField,
  password: z.string().min(8, 'Password must be at least 8 characters'),
  confirm_password: z.string()
}).refine((data) => data.password === data.confirm_password, {
  message: "Passwords don't match",
  path: ["confirm_password"],
});

export type RegisterFormData = z.infer<typeof registerSchema>;
