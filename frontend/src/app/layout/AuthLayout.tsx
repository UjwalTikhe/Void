import { Outlet } from 'react-router-dom';
import { BrandLogo } from './BrandLogo';

export function AuthLayout() {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md flex flex-col items-center">
        <BrandLogo className="w-14 h-14 mb-4" />
        <h2 className="text-center text-3xl font-bold tracking-tight text-slate-100">
          DataMentor AI
        </h2>
        <p className="mt-2 text-center text-sm text-slate-400">
          Dataset profiling, preprocessing guidance, and model recommendations
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-slate-900/80 py-8 px-4 shadow-xl shadow-black/50 border border-slate-800 sm:rounded-2xl sm:px-10">
          <Outlet />
        </div>
      </div>
    </div>
  );
}
