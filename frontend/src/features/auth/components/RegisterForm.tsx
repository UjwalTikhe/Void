import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';
import { getApiErrorMessage } from '@/lib/apiError';
import { registerSchema, RegisterFormData } from '../schemas/auth.schema';
import { useAuthContext } from '../context/AuthContext';
import { AlertCircle } from 'lucide-react';
import { toast } from 'sonner';

export function RegisterForm() {
  const { register: registerUser } = useAuthContext();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema)
  });

  const onSubmit = async (data: RegisterFormData) => {
    try {
      setServerError(null);
      await registerUser({
        email: data.email,
        password: data.password,
        full_name: data.full_name
      });
      toast.success('Account created successfully');
      navigate('/');
    } catch (error: unknown) {
      setServerError(getApiErrorMessage(error, 'Failed to create account'));
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {serverError && (
          <div className="bg-red-500/10 border border-red-500/50 rounded-md p-3 flex items-start gap-2 text-sm text-red-400">
            <AlertCircle className="w-5 h-5 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}
        
        <Input
          label="Full Name"
          type="text"
          autoComplete="name"
          error={errors.full_name?.message}
          {...register('full_name')}
        />
        
        <Input
          label="Email address"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register('email')}
        />
        
        <Input
          label="Password"
          type="password"
          autoComplete="new-password"
          error={errors.password?.message}
          {...register('password')}
        />
        
        <Input
          label="Confirm Password"
          type="password"
          autoComplete="new-password"
          error={errors.confirm_password?.message}
          {...register('confirm_password')}
        />

        <Button type="submit" className="w-full mt-6" isLoading={isSubmitting}>
          Create account
        </Button>
      </form>
      
      <p className="mt-6 text-center text-sm text-slate-400">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-indigo-400 hover:text-indigo-300">
          Sign in
        </Link>
      </p>
    </motion.div>
  );
}
