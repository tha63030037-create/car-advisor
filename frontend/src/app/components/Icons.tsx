import React from "react";

/* Small solid monochrome icon set (drawn for KUI CAR). Colour follows currentColor. */
const P: Record<string, React.ReactNode> = {
  bolt: <path d="M13.2 2 4.5 13.6h5.9L9.6 22l9.9-12.4h-6.2z" />,
  battery: <path d="M9 2h6v2h2a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h2zm3.6 5.5-3 5h2.2l-.5 3.5 3.1-5.2h-2.3z" fillRule="evenodd" />,
  suv: <><path d="M2.5 15.5v-3a1.6 1.6 0 0 1 1.1-1.5L5.4 7.9A2 2 0 0 1 7.2 7h8.1a2 2 0 0 1 1.6.8l2.1 3 1.9.6c.7.2 1.1.8 1.1 1.5v2.6h-1.6a3 3 0 0 0-5.8 0H9.4a3 3 0 0 0-5.8 0z" /><circle cx="6.5" cy="16.5" r="2.2" /><circle cx="16.8" cy="16.5" r="2.2" /></>,
  sedan: <><path d="M2.5 15.5v-2.4c0-.7.5-1.3 1.2-1.5l3.2-.9 2.3-2.4A2 2 0 0 1 10.7 7.7h4a2 2 0 0 1 1.6.8l1.7 2.4 2.5.8c.7.2 1.2.9 1.2 1.6v2.2h-1.6a3 3 0 0 0-5.8 0H9.4a3 3 0 0 0-5.8 0z" /><circle cx="6.5" cy="16.5" r="2.2" /><circle cx="16.8" cy="16.5" r="2.2" /></>,
  hatch: <><path d="M2.5 15.5v-3.2c0-.7.5-1.3 1.2-1.5l2.8-.9 2-2.3A2 2 0 0 1 10 7h5.2c.7 0 1.3.3 1.7.9l1.8 3 2.8 1c.7.2 1.2.9 1.2 1.6v2h-1.6a3 3 0 0 0-5.8 0H9.4a3 3 0 0 0-5.8 0z" /><circle cx="6.5" cy="16.5" r="2.2" /><circle cx="16.8" cy="16.5" r="2.2" /></>,
  pickup: <><path d="M2.5 15.5V11a1.5 1.5 0 0 1 1.5-1.5h7.4l2-2.5h3.2l2 2.5H20a1.5 1.5 0 0 1 1.5 1.5v4.5h-1.6a3 3 0 0 0-5.8 0H9.4a3 3 0 0 0-5.8 0z" /><circle cx="6.5" cy="16.5" r="2.2" /><circle cx="16.8" cy="16.5" r="2.2" /></>,
  seats: <path d="M8 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm8.5 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM2 21v-2.5A5.5 5.5 0 0 1 7.5 13h1A5.5 5.5 0 0 1 14 18.5V21zm13.6-7.9a5.5 5.5 0 0 1 2.9-.1h.5A4.5 4.5 0 0 1 23.500 17.500V21h-7v-2.500c0-1.800-.4-3.600-1.300-5.100z" />,
  tag: <path d="M3 3h8.2l9.800 9.800-8.200 8.200L3 11.200zm4.500 3.200a1.600 1.600 0 1 0 0 3.200 1.600 1.600 0 0 0 0-3.200z" fillRule="evenodd" />,
  shield: <path d="M12 2 4 5.200v6c0 4.900 3.300 9.300 8 10.800 4.700-1.500 8-5.900 8-10.800v-6zm0 5.300 1.400 2.800 3.100.4-2.300 2.100.6 3.100L12 14.200l-2.800 1.500.6-3.100-2.300-2.100 3.100-.4z" fillRule="evenodd" />,
};

export default function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return (
    <svg className="kc-ic" width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden focusable="false">
      {P[name] ?? null}
    </svg>
  );
}
