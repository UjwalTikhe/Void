import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useNavigate } from 'react-router-dom';
import { Modal } from '@/components/ui/Modal';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';
import { projectSchema } from '../schemas/project.schema';
import { CreateProjectData } from '../types/project.types';
import { useCreateProject } from '../hooks/useProjects';

interface CreateProjectModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function CreateProjectModal({ isOpen, onClose }: CreateProjectModalProps) {
  const navigate = useNavigate();
  const createProject = useCreateProject();
  
  const { register, handleSubmit, formState: { errors }, reset } = useForm<CreateProjectData>({
    resolver: zodResolver(projectSchema)
  });

  const onSubmit = async (data: CreateProjectData) => {
    try {
      const result = await createProject.mutateAsync(data);
      reset();
      onClose();
      navigate(`/projects/${result.id}`);
    } catch (e) {
      // Error handled by hook
    }
  };

  const handleClose = () => {
    reset();
    onClose();
  };

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title="Create New Project">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <Input
          label="Project Name *"
          placeholder="e.g. Q3 Sales Forecasting"
          error={errors.name?.message}
          {...register('name')}
        />
        
        <div>
          <label className="block text-sm font-medium text-slate-300 mb-1">
            Description
          </label>
          <textarea
            className="flex w-full rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent min-h-[80px] resize-y"
            placeholder="Brief overview of the project..."
            {...register('description')}
          />
          {errors.description && <p className="mt-1 text-sm text-red-500">{errors.description.message}</p>}
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-300 mb-1">
            Business Requirement
          </label>
          <textarea
            className="flex w-full rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent min-h-[120px] resize-y"
            placeholder="Describe what you want to predict or analyze, e.g. 'I want to predict whether a customer will churn in the next 30 days based on their usage behavior.'"
            {...register('requirement')}
          />
          {errors.requirement && <p className="mt-1 text-sm text-red-500">{errors.requirement.message}</p>}
        </div>

        <div className="flex justify-end gap-3 pt-4 border-t border-slate-800">
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" isLoading={createProject.isPending}>
            Create Project
          </Button>
        </div>
      </form>
    </Modal>
  );
}
