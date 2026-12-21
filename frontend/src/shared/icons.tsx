import type { ReactElement, SVGProps } from 'react';

type IconProps = SVGProps<SVGSVGElement> & { size?: number };

function Svg({ size = 20, children, ...rest }: IconProps & { children: ReactElement | ReactElement[] }): ReactElement {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {children}
    </svg>
  );
}

export function LogoMark({ size = 26 }: { size?: number }): ReactElement {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 26 26"
      fill="none"
      aria-hidden="true"
      focusable="false"
      className="logo__mark"
    >
      <path
        d="M6.5 0H19.5C23.09 0 26 2.91 26 6.5V19.5C26 23.09 23.09 26 19.5 26H6.5C2.91 26 0 23.09 0 19.5V6.5C0 2.91 2.91 0 6.5 0Z"
        fill="var(--pine)"
      />
      <path
        d="M5.36 18.85C7.64 18.85 7.96 14.46 10.73 14.46C13.08 14.46 13.33 18.53 15.52 18.53C16.98 18.53 17.79 17.71 18.44 16.9"
        stroke="var(--paper)"
        strokeWidth={1.79}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="19.01" cy="16.74" r="2.03" fill="var(--amber)" stroke="var(--paper)" strokeWidth={1.06} />
    </svg>
  );
}

export function IconPlus(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M10 4.5v11M4.5 10h11" />
    </Svg>
  );
}

export function IconCalendar(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <rect x="3" y="4.5" width="14" height="12.5" rx="2" />
      <path d="M3 8.5h14M7 3v3M13 3v3" />
    </Svg>
  );
}

export function IconMapPin(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M10 17.5c3.5-3.6 5.5-6.2 5.5-8.7A5.5 5.5 0 0 0 4.5 8.8c0 2.5 2 5.1 5.5 8.7Z" />
      <circle cx="10" cy="8.6" r="2" />
    </Svg>
  );
}

export function IconUsers(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="8" cy="7" r="3" />
      <path d="M3 16.5c0-2.6 2.2-4.5 5-4.5s5 1.9 5 4.5" />
      <path d="M13.5 5.2a3 3 0 0 1 0 5.6M14 12.2c2 .5 3.5 2 3.5 4.3" />
    </Svg>
  );
}

export function IconSearch(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="9" cy="9" r="5" />
      <path d="M13 13l4 4" />
    </Svg>
  );
}

export function IconArrowLeft(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M15.5 10h-11M9 5.5 4.5 10 9 14.5" />
    </Svg>
  );
}

export function IconChevronUp(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M5 12.5 10 7.5l5 5" />
    </Svg>
  );
}

export function IconChevronDown(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M5 7.5 10 12.5l5-5" />
    </Svg>
  );
}

export function IconChevronRight(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M7.5 5 12.5 10l-5 5" />
    </Svg>
  );
}

export function IconGrip(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M8 5v10M12 5v10" strokeWidth={1.6} />
    </Svg>
  );
}

export function IconTrash(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M4 6h12M8 6V4.5h4V6M6 6l.8 10.5h6.4L14 6" />
      <path d="M8.5 9v5M11.5 9v5" />
    </Svg>
  );
}

export function IconPencil(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M13.5 3.5a2.1 2.1 0 0 1 3 3L6.5 16.5l-4 1 1-4 10-10Z" />
    </Svg>
  );
}

export function IconX(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M5.5 5.5l9 9M14.5 5.5l-9 9" />
    </Svg>
  );
}

export function IconCheck(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M4.5 10.5 8 14l7.5-8" />
    </Svg>
  );
}

export function IconCheckCircle(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M17.5 9.3v.7a7.5 7.5 0 1 1-4.4-6.8" />
      <path d="M17.5 4 10 11.5 7.7 9.2" />
    </Svg>
  );
}

export function IconAlertCircle(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="10" cy="10" r="7.5" />
      <path d="M10 6.8v3.6M10 13.2h.01" />
    </Svg>
  );
}

export function IconAlertTriangle(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M8.7 3.6 2.5 14a1.5 1.5 0 0 0 1.3 2.2h12.4a1.5 1.5 0 0 0 1.3-2.2L11.3 3.6a1.5 1.5 0 0 0-2.6 0Z" />
      <path d="M10 8v3.5M10 14h.01" />
    </Svg>
  );
}

export function IconRefresh(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M3 10a7 7 0 1 0 2-4.9L3 7" />
      <path d="M3 3.5V7h3.5" />
    </Svg>
  );
}

export function IconWifi(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M2.5 7.6a11 11 0 0 1 15 0M5.2 10.7a7.2 7.2 0 0 1 9.6 0M8 13.8a3.2 3.2 0 0 1 4 0M10 17h.01" />
    </Svg>
  );
}

export function IconClock(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 6v4.3l2.6 1.7" />
    </Svg>
  );
}

export function IconMail(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <rect x="2.5" y="4.5" width="15" height="11" rx="2" />
      <path d="m3.5 6 6.5 4.5L16.5 6" />
    </Svg>
  );
}

export function IconMenu(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M3.5 6h13M3.5 10h13M3.5 14h13" strokeWidth={1.6} />
    </Svg>
  );
}

export function IconEye(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z" />
      <circle cx="10" cy="10" r="2" />
    </Svg>
  );
}

export function IconEyeOff(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M2 10s3-5 8-5c1.4 0 2.6.4 3.6 1M18 10s-3 5-8 5c-1.4 0-2.6-.4-3.6-1" />
      <path d="M3.5 3.5l13 13" />
    </Svg>
  );
}

export function IconLock(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <rect x="4.5" y="8.5" width="11" height="8" rx="2" />
      <path d="M7 8.5V6.5a3 3 0 0 1 6 0v2" />
    </Svg>
  );
}

export function IconLogout(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M12 4.5H6.5A1.5 1.5 0 0 0 5 6v8a1.5 1.5 0 0 0 1.5 1.5H12" />
      <path d="M9 10h7.5M14 7.5 16.5 10 14 12.5" />
    </Svg>
  );
}

export function IconInfo(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 9v4.5M10 6.6v.2" />
    </Svg>
  );
}

export function IconSliders(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M4 6h12M4 10h12M4 14h12" strokeWidth={1.6} />
      <circle cx="8" cy="6" r="1.6" fill="var(--surface)" />
      <circle cx="13" cy="10" r="1.6" fill="var(--surface)" />
      <circle cx="7" cy="14" r="1.6" fill="var(--surface)" />
    </Svg>
  );
}

export function IconFlag(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <path d="M5 17V4M5 4.5h9l-1.5 3 1.5 3H5" />
    </Svg>
  );
}

export function IconRoute(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="5.5" cy="15" r="2" />
      <circle cx="14.5" cy="5" r="2" />
      <path d="M7.3 14.2c3.5-1 1.4-6.4 5.4-7.9" strokeDasharray="0" />
    </Svg>
  );
}

export function IconSun(props: IconProps): ReactElement {
  return (
    <Svg {...props}>
      <circle cx="10" cy="10" r="3.5" />
      <path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.6 4.6l1.4 1.4M14 14l1.4 1.4M15.4 4.6 14 6M6 14l-1.4 1.4" />
    </Svg>
  );
}
