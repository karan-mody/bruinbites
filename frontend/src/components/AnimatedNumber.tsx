import { useCountUp } from "../motion";

interface Props {
  value: number;
  format?: (value: number) => string;
}

/** A number that counts toward its value (instantly when reduced motion is on). */
export function AnimatedNumber({ value, format = (v) => String(Math.round(v)) }: Props) {
  return <>{format(useCountUp(value))}</>;
}
