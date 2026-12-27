import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { APP_VERSION } from '@/lib/version';
import { useLoadUpdateStatus, useUpdateStatus } from '@/hooks/use-update-check';
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  useSidebar,
} from '@/components/ui/sidebar';
import {
  LayoutDashboard,
  Activity,
  Map,
  BarChart2,
  Bike,
  Settings,
  HelpCircle,
  Calendar,
  Trophy,
  TrendingUp,
  Heart,
  BarChart,
  GitCompare,
  Cookie,
  SunMoon,
  Fingerprint,
  ChevronDown,
  Layers,
  Upload,
  Flag,
} from 'lucide-react';

interface NavSubItem {
  href: string;
  label: string;
  icon?: React.ReactNode;
}

interface NavGroup {
  href: string;
  label: string;
  icon: React.ReactNode;
  prefixes: string[];
  children?: NavSubItem[];
}

// `label` ist ein i18n-Key (common.json, Namespace "nav") – Übersetzung erst beim Rendern
// via t(), damit die Sidebar auf Sprachwechsel reagiert.
const navGroups: NavGroup[] = [
  {
    href: '/',
    label: 'nav.dashboard',
    icon: <LayoutDashboard size={16} />,
    prefixes: ['/'],
  },
  {
    href: '/activities',
    label: 'nav.activities',
    icon: <Activity size={16} />,
    prefixes: ['/activities', '/calendar', '/best'],
    children: [
      { href: '/activities', label: 'nav.activitiesList', icon: <Activity size={13} /> },
      { href: '/calendar',   label: 'nav.calendar', icon: <Calendar size={13} /> },
      { href: '/best',       label: 'nav.best', icon: <Trophy size={13} /> },
    ],
  },
  {
    href: '/heatmap',
    label: 'nav.map',
    icon: <Map size={16} />,
    prefixes: ['/heatmap', '/route-comparison', '/segments'],
    children: [
      { href: '/heatmap',  label: 'nav.heatmap', icon: <Map size={13} /> },
      { href: '/route-comparison', label: 'nav.routeComparison', icon: <GitCompare size={13} /> },
      { href: '/segments', label: 'nav.segments', icon: <Flag size={13} /> },
    ],
  },
  {
    href: '/progress',
    label: 'nav.analysis',
    icon: <BarChart2 size={16} />,
    prefixes: ['/progress', '/hrcurve', '/cadence', '/form', '/tempcorr', '/stats', '/wrapped', '/calories', '/speed-trend', '/weekend', '/fitness', '/zone-distribution'],
    children: [
      { href: '/fitness',       label: 'nav.fitnessScore',    icon: <Fingerprint size={13} /> },
      { href: '/hrcurve',       label: 'nav.hrAnalysis', icon: <Heart size={13} /> },
      { href: '/cadence',       label: 'nav.cadence', icon: <Activity size={13} /> },
      { href: '/zone-distribution', label: 'nav.zoneDistribution', icon: <Layers size={13} /> },
      { href: '/form',          label: 'nav.form', icon: <TrendingUp size={13} /> },
      { href: '/tempcorr',      label: 'nav.weatherPerformance', icon: <BarChart size={13} /> },
      { href: '/calories',      label: 'nav.calories', icon: <Cookie size={13} /> },
      { href: '/speed-trend',   label: 'nav.speedTrend', icon: <TrendingUp size={13} /> },
      { href: '/weekend',       label: 'nav.weekdayAnalysis', icon: <SunMoon size={13} /> },
      { href: '/progress',      label: 'nav.yearOverview', icon: <TrendingUp size={13} /> },
      { href: '/wrapped',       label: 'nav.yearWrapped', icon: <Trophy size={13} /> },
    ],
  },
  {
    href: '/bikes',
    label: 'nav.bikes',
    icon: <Bike size={16} />,
    prefixes: ['/bikes'],
    children: [
      { href: '/bikes',                label: 'nav.bikesOverview', icon: <Bike size={13} /> },
      { href: '/bikes/compare',        label: 'nav.bikesCompare', icon: <GitCompare size={13} /> },
    ],
  },
];

export function AppSidebar() {
  const { t } = useTranslation('common');
  const location = useLocation();
  const { isMobile, setOpenMobile } = useSidebar();
  const p = location.pathname;
  useLoadUpdateStatus();
  const updateStatus = useUpdateStatus();

  // Untermenüs standardmäßig aufgeklappt, einzeln zuklappbar
  const [expanded, setExpanded] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(navGroups.filter(g => g.children).map(g => [g.href, true]))
  );

  function toggleExpanded(href: string) {
    setExpanded(prev => ({ ...prev, [href]: !prev[href] }));
  }

  function isGroupActive(prefixes: string[]) {
    if (prefixes.length === 1 && prefixes[0] === '/') return p === '/';
    return prefixes.some(prefix => p.startsWith(prefix));
  }

  function isSubActive(href: string) {
    if (href === '/activities') return p === '/activities' || (p.startsWith('/activities/') && !p.startsWith('/activities/stats'));
    if (href === '/bikes') return p === '/bikes';
    return p === href || p.startsWith(href + '/');
  }

  // Klick auf einen Menülink schließt das mobile Overlay – sonst wechselt die Seite unsichtbar darunter
  function closeMobileOnNavigate(e: React.MouseEvent) {
    if (isMobile && (e.target as HTMLElement).closest('a')) setOpenMobile(false);
  }

  return (
    <Sidebar>
      <SidebarHeader onClick={closeMobileOnNavigate} className="border-b border-sidebar-border">
        <Link to="/" className="flex items-center gap-2 px-2 py-3">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary">
            <Bike size={15} className="text-primary-foreground" />
          </div>
          <span className="font-semibold text-base tracking-tight">WattLoom Cycling</span>
        </Link>
      </SidebarHeader>

      <SidebarContent onClick={closeMobileOnNavigate}>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              {navGroups.map(group => {
                const active = isGroupActive(group.prefixes);
                return (
                  <SidebarMenuItem key={group.href}>
                    <SidebarMenuButton
                      render={<Link to={group.href} />}
                      isActive={active && !group.children}
                    >
                      {group.icon}
                      <span>{t(group.label)}</span>
                    </SidebarMenuButton>

                    {group.children && (
                      <SidebarMenuAction
                        onClick={(e: React.MouseEvent) => {
                          e.preventDefault();
                          e.stopPropagation();
                          toggleExpanded(group.href);
                        }}
                        aria-label={expanded[group.href] ? t('nav.collapseSubmenu') : t('nav.expandSubmenu')}
                      >
                        <ChevronDown
                          size={14}
                          className={`transition-transform ${expanded[group.href] ? '' : '-rotate-90'}`}
                        />
                      </SidebarMenuAction>
                    )}

                    {group.children && expanded[group.href] && (
                      <SidebarMenuSub>
                        {group.children.map(sub => (
                          <SidebarMenuSubItem key={sub.href}>
                            <SidebarMenuSubButton
                              render={<Link to={sub.href} />}
                              isActive={isSubActive(sub.href)}
                            >
                              {sub.icon}
                              <span>{t(sub.label)}</span>
                            </SidebarMenuSubButton>
                          </SidebarMenuSubItem>
                        ))}
                      </SidebarMenuSub>
                    )}
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter onClick={closeMobileOnNavigate} className="border-t border-sidebar-border">
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              render={<Link to="/calculations" />}
              isActive={p === '/calculations'}
            >
              <HelpCircle size={16} />
              <span>{t('nav.calculations')}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton
              render={<Link to="/import" />}
              isActive={p === '/import'}
            >
              <Upload size={16} />
              <span>{t('nav.import')}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton
              render={<Link to="/settings" />}
              isActive={p === '/settings'}
            >
              <Settings size={16} />
              <span>{t('nav.settings')}</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
        <div className="flex flex-wrap items-center gap-x-2 px-3 py-2 text-xs text-muted-foreground">
          <span>v{APP_VERSION}</span>
          {updateStatus?.update_available && updateStatus.url && (
            <a href={updateStatus.url} target="_blank" rel="noreferrer" className="font-medium text-primary-strong underline">
              {t('updateCheck.available', { version: updateStatus.latest })}
            </a>
          )}
        </div>
      </SidebarFooter>
    </Sidebar>
  );
}
