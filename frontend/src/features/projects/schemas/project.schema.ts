import { z } from 'zod';

export const projectSchema = z.object({
  name: z.string().min(1, 'Project name is required').max(200, 'Name is too long'),
  description: z.string().max(1000, 'Description is too long').optional(),
  requirement: z.string().max(5000, 'Requirements are too long').optional(),
});
