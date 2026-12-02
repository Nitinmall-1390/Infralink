/* Shared hexagon logo mark — signal-orange node inside a link outline. */
export default function LogoMark({ size = 26 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path
        d="M16 2.5 28 9.5v13L16 29.5 4 22.5v-13L16 2.5Z"
        stroke="#FC4C02"
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="16" r="4" fill="#FC4C02" />
      <path d="M16 6.5v5.5M16 20v5.5M9.5 12.25l4.8 2.75M17.7 17l4.8 2.75M22.5 12.25 17.7 15M14.3 17l-4.8 2.75"
        stroke="#FC4C02" strokeWidth="1.2" opacity="0.45" />
    </svg>
  );
}
