import type { CategoryId } from '../types';

export function formatCAD(value: number): string {
  const hasCents = Math.round(value * 100) % 100 !== 0;
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency: 'CAD',
    minimumFractionDigits: hasCents ? 2 : 0,
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatRelativeTime(iso: string): string {
  const ts = new Date(iso).getTime();
  if (Number.isNaN(ts)) return iso;
  const diffMin = Math.round((Date.now() - ts) / 60000);
  if (diffMin < 1) return 'just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.round(diffHr / 24);
  return `${diffDays}d ago`;
}

export const CATEGORY_META: Record<
  CategoryId,
  { label: string; shortLabel: string; description: string }
> = {
  all: {
    label: 'All Deals',
    shortLabel: 'All',
    description: 'Every discounted ski, snowboard, outerwear, and backcountry item in Canada',
  },
  skis: {
    label: 'Skis, Boots & Bindings',
    shortLabel: 'Skis',
    description: 'Alpine & cross-country skis, ski boots, bindings, and poles',
  },
  snowboards: {
    label: 'Snowboards, Boots & Bindings',
    shortLabel: 'Snowboards',
    description: 'Snowboards, snowboard boots, and bindings',
  },
  outerwear: {
    label: 'Outerwear, Helmets & Goggles',
    shortLabel: 'Outerwear & Gear',
    description: 'Jackets, bibs, helmets, goggles, gloves, and layers',
  },
  backcountry: {
    label: 'Backcountry & Avalanche',
    shortLabel: 'Backcountry',
    description: 'Splitboards, touring gear, climbing skins, beacons, shovels & probes',
  },
};

export const PROVINCE_NAMES: Record<string, string> = {
  BC: 'British Columbia',
  AB: 'Alberta',
  SK: 'Saskatchewan',
  MB: 'Manitoba',
  ON: 'Ontario',
  QC: 'Quebec',
  NB: 'New Brunswick',
  NS: 'Nova Scotia',
};
