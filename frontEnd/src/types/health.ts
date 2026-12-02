export interface DependencyHealth {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  detail: string;
}

export interface SystemHealth {
  service: string;
  version: string;
  environment: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  checked_at: string;
  dependencies: DependencyHealth[];
}
