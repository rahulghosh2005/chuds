import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { Activity, TrendingUp, TrendingDown, AlertCircle, CheckCircle2 } from 'lucide-react';

export interface ActivityItem {
  id: string;
  type: 'strategy' | 'model' | 'backtest' | 'system';
  action: string;
  description: string;
  timestamp: string;
  status?: 'success' | 'error' | 'pending' | 'running';
}

interface ActivityFeedProps {
  activities: ActivityItem[];
  className?: string;
}

const typeColors: Record<ActivityItem['type'], string> = {
  strategy: 'bg-blue-100 text-blue-800 border-blue-200',
  model: 'bg-purple-100 text-purple-800 border-purple-200',
  backtest: 'bg-green-100 text-green-800 border-green-200',
  system: 'bg-gray-100 text-gray-800 border-gray-200',
};

const statusColors: Record<NonNullable<ActivityItem['status']>, string> = {
  success: 'bg-green-500',
  error: 'bg-red-500',
  pending: 'bg-yellow-500',
  running: 'bg-blue-500',
};

const statusIcons: Record<NonNullable<ActivityItem['status']>, typeof Activity> = {
  success: CheckCircle2,
  error: AlertCircle,
  pending: Activity,
  running: TrendingUp,
};

function formatTimestamp(timestamp: string): string {
  const date = new Date(timestamp);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) {
    return 'Just now';
  } else if (diffMins < 60) {
    return `${diffMins}m ago`;
  } else if (diffHours < 24) {
    return `${diffHours}h ago`;
  } else if (diffDays < 7) {
    return `${diffDays}d ago`;
  } else {
    return date.toLocaleDateString();
  }
}

export function ActivityFeed({ activities, className }: ActivityFeedProps) {
  return (
    <Card className={cn('', className)}>
      <CardHeader>
        <CardTitle>Recent Activity</CardTitle>
      </CardHeader>
      <CardContent>
        {activities.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            No recent activity
          </div>
        ) : (
          <div className="space-y-4">
            {activities.map((activity) => {
              const StatusIcon =
                activity.status && statusIcons[activity.status]
                  ? statusIcons[activity.status]
                  : Activity;

              return (
                <div
                  key={activity.id}
                  className="flex items-start space-x-4 pb-4 border-b last:border-0 last:pb-0"
                >
                  <div className="flex-shrink-0 mt-1">
                    {activity.status ? (
                      <div
                        className={cn(
                          'h-2 w-2 rounded-full',
                          statusColors[activity.status]
                        )}
                      />
                    ) : (
                      <StatusIcon className="h-4 w-4 text-muted-foreground" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-2">
                        <Badge
                          variant="outline"
                          className={cn('text-xs', typeColors[activity.type])}
                        >
                          {activity.type}
                        </Badge>
                        <span className="text-sm font-medium">
                          {activity.action}
                        </span>
                      </div>
                      <span className="text-xs text-muted-foreground">
                        {formatTimestamp(activity.timestamp)}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {activity.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
