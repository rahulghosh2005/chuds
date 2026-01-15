import Link from 'next/link';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Strategy } from '@/types/strategy';
import { Edit, Trash2, ExternalLink, Calendar } from 'lucide-react';
import { cn } from '@/lib/utils';

interface StrategyCardProps {
  strategy: Strategy;
  onDelete?: (id: string) => void;
  className?: string;
}

export function StrategyCard({ strategy, onDelete, className }: StrategyCardProps) {
  const config = strategy.config;
  const symbols = config.symbols || [];
  const timeframe = config.timeframe || '1d';

  const handleDelete = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (onDelete && window.confirm(`Are you sure you want to delete "${strategy.name}"?`)) {
      onDelete(strategy.id);
    }
  };

  return (
    <Card className={cn('hover:shadow-lg transition-shadow', className)}>
      <Link href={`/strategies/${strategy.id}`}>
        <CardHeader>
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <CardTitle className="text-lg mb-2">{strategy.name}</CardTitle>
              <CardDescription className="line-clamp-2">
                {strategy.config.description || 'No description'}
              </CardDescription>
            </div>
            <Badge variant="outline" className="ml-2">
              v{strategy.version}
            </Badge>
          </div>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            <div>
              <div className="text-xs text-muted-foreground mb-1">Symbols</div>
              <div className="flex flex-wrap gap-1">
                {symbols.slice(0, 3).map((symbol) => (
                  <Badge key={symbol} variant="secondary" className="text-xs">
                    {symbol}
                  </Badge>
                ))}
                {symbols.length > 3 && (
                  <Badge variant="secondary" className="text-xs">
                    +{symbols.length - 3}
                  </Badge>
                )}
              </div>
            </div>
            <div className="flex items-center justify-between text-sm">
              <div className="flex items-center text-muted-foreground">
                <Calendar className="h-3 w-3 mr-1" />
                {new Date(strategy.created_at).toLocaleDateString()}
              </div>
              <Badge variant="outline">{timeframe}</Badge>
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex justify-between gap-2 pt-4">
          <Link href={`/strategies/${strategy.id}`}>
            <Button variant="outline" size="sm" onClick={(e) => e.stopPropagation()}>
              <ExternalLink className="h-4 w-4 mr-2" />
              View
            </Button>
          </Link>
          <div className="flex gap-2">
            <Link href={`/strategies/${strategy.id}/edit`}>
              <Button variant="ghost" size="sm" onClick={(e) => e.stopPropagation()}>
                <Edit className="h-4 w-4" />
              </Button>
            </Link>
            {onDelete && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleDelete}
                className="text-destructive hover:text-destructive"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            )}
          </div>
        </CardFooter>
      </Link>
    </Card>
  );
}
