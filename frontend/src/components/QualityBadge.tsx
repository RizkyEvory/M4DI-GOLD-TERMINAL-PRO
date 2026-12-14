import React from 'react';
import type { QualityStatus } from '../types/terminal';

const STYLE_MAP: Record<QualityStatus, string> = {
  LIVE: 'bg-[#16B981]/15 text-[#16B981] border-[#16B981]/40',
  DELAYED: 'bg-[#E6B84A]/15 text-[#E6B84A] border-[#E6B84A]/40',
  STALE: 'bg-[#EF5350]/15 text-[#EF5350] border-[#EF5350]/40',
  OFFLINE: 'bg-[#91A0B5]/15 text-[#91A0B5] border-[#91A0B5]/30',
  UNVERIFIED: 'bg-[#E5A83B]/15 text-[#E5A83B] border-[#E5A83B]/40',
};

export const QualityBadge: React.FC<{ status?: QualityStatus | string; compact?: boolean }> = ({
  status = 'OFFLINE',
  compact = false,
}) => {
  const norm = (status in STYLE_MAP ? status : 'UNVERIFIED') as QualityStatus;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border font-mono uppercase tracking-wider ${
        compact ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-[11px]'
      } ${STYLE_MAP[norm]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {norm}
    </span>
  );
};
