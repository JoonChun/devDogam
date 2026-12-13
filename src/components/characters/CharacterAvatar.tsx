import { CHARACTERS, getCharacterIndex } from "@/lib/characters";
import styles from "./CharacterAvatar.module.css";

interface Props {
  agentName: string;
  size?: "manager" | "doje" | "king";
  className?: string;
}

const SIZE_MAP = {
  manager: 64,
  doje: 40,
  king: 80,
} as const;

export default function CharacterAvatar({
  agentName,
  size = "manager",
  className,
}: Props) {
  const character = CHARACTERS[agentName];
  if (!character) {
    console.warn(
      `[CharacterAvatar] 알 수 없는 agentName: "${agentName}". CHARACTERS에 등록되지 않은 키요.`
    );
    return null;
  }

  const px = SIZE_MAP[size];

  const idx = getCharacterIndex(agentName);
  const delay = idx >= 0 ? (idx * 0.2) % 2 : 0; // 0~2초 sttagger

  // 대기 흔들기는 CSS 루프(CharacterAvatar.module.css). SSR·클라이언트 결과가 같고
  // reduced motion 은 미디어 쿼리가 끈다.
  return (
    <div className={styles.bob} style={{ animationDelay: `${delay}s` }}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={`/characters/${agentName}.svg`}
        alt={character.displayName}
        width={px}
        height={px}
        className={className}
        draggable={false}
      />
    </div>
  );
}
