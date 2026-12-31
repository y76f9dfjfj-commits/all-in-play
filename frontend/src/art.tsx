import {
  Cat,
  KeyRound,
  Apple,
  Moon,
  Star,
  Sun,
  CloudRain,
  Rainbow,
  Umbrella,
  Coffee,
  Fish,
  Bird,
  Leaf,
  Flame,
  Snowflake,
  Heart,
  LockKeyhole,
  Clock,
  Book,
  Guitar,
  Drum,
  Headphones,
  Bell,
  Gift,
  Cake,
  Candy,
  Cherry,
  Carrot,
  Pizza,
  IceCreamCone,
  Croissant,
  Flower,
  TreePine,
  Rocket,
  Plane,
  Car,
  TrainFront,
  Bike,
  Ship,
  Anchor,
  Crown,
  Diamond,
  Lightbulb,
  Camera,
  Paintbrush,
  Scissors,
  Glasses,
  Tent,
  Newspaper,
  Brain,
  FlaskConical,
  Compass,
  Bot,
  Factory,
  type LucideIcon,
} from "lucide-react";
const symbols =
  "Кот Ключ Яблоко Месяц Звезда Солнце Дождь Радуга Зонт Чашка Рыба Птица Лист Пламя Снежинка Сердце Замок Часы Книга Гитара Барабан Наушники Колокол Подарок Торт Конфета Вишня Морковь Пицца Мороженое Круассан Цветок Дерево Ракета Самолёт Машина Поезд Велосипед Корабль Якорь Корона Бриллиант Лампа Камера Кисть Ножницы Очки Палатка".split(
    " ",
  );
const icons = [
  Cat,
  KeyRound,
  Apple,
  Moon,
  Star,
  Sun,
  CloudRain,
  Rainbow,
  Umbrella,
  Coffee,
  Fish,
  Bird,
  Leaf,
  Flame,
  Snowflake,
  Heart,
  LockKeyhole,
  Clock,
  Book,
  Guitar,
  Drum,
  Headphones,
  Bell,
  Gift,
  Cake,
  Candy,
  Cherry,
  Carrot,
  Pizza,
  IceCreamCone,
  Croissant,
  Flower,
  TreePine,
  Rocket,
  Plane,
  Car,
  TrainFront,
  Bike,
  Ship,
  Anchor,
  Crown,
  Diamond,
  Lightbulb,
  Camera,
  Paintbrush,
  Scissors,
  Glasses,
  Tent,
];
export const hues = [
  "#57e5cd",
  "#ffb45c",
  "#c89aff",
  "#ff839c",
  "#98df6e",
  "#69caff",
  "#ffd566",
  "#e8a4ff",
];
export function SymbolCard({ name }: { name: string }) {
  const i = symbols.indexOf(name),
    Icon = icons[i];
  return (
    <span className="symbol">
      {Icon && <Icon color={hues[i % 8]} />} {name}
    </span>
  );
}
export function Avatar({ n }: { n: number }) {
  return (
    <svg viewBox="0 0 64 64" width="48" height="48" aria-hidden="true">
      <g fill={hues[n]}>
        {n % 2 === 0 ? (
          <path d="M7 25L8 4 25 14H39L56 4 57 25Z" />
        ) : (
          <>
            <ellipse cx="16" cy="17" rx="10" ry={n === 1 ? 17 : 10} />
            <ellipse cx="48" cy="17" rx="10" ry={n === 1 ? 17 : 10} />
          </>
        )}
        <rect x="5" y="12" width="54" height="47" rx={n % 3 === 0 ? 14 : 23} />
      </g>
      <g fill="#16213e">
        {n > 3 && <rect x="10" y="22" width="44" height="16" rx="8" />}
        {[21, 43].map((x) => (
          <ellipse
            key={x}
            cx={x}
            cy="30"
            rx="4"
            ry={(n % 3) + 4}
            fill={n > 3 ? "white" : "#16213e"}
          />
        ))}
        <path
          d={n % 3 === 1 ? "M26 43Q32 51 38 43" : "M25 42Q32 47 39 42"}
          fill="none"
          stroke="#16213e"
          strokeWidth="3"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}
const covers: Record<string, LucideIcon> = {
  quiz: Brain,
  clues: Brain,
  cipher: KeyRound,
  sync: LockKeyhole,
  news: Newspaper,
  photo: Camera,
  creature: Bot,
  treasure: Compass,
  memory: Brain,
  witnesses: Camera,
  potion: FlaskConical,
  factory: Factory,
};
export function Cover({ id }: { id: string }) {
  const Icon = covers[id];
  return (
    <div className="cover">
      <i />
      <Star className="star1" fill="currentColor" />
      <Star className="star2" fill="currentColor" />
      <Icon className="hero" strokeWidth={1.75} />
    </div>
  );
}
export function Logo() {
  return (
    <div className="logo">
      <svg width="48" height="40" viewBox="0 0 48 40">
        <path fill="#9c7aff" d="M1 30L13 5Q17 -2 21 5L35 33H4Q0 33 1 30" />
        <circle cx="31" cy="22" r="15" fill="#45ebc5" />
        <path d="M26 14L39 22 26 30Z" fill="#11192f" />
      </svg>
      ALL IN <b>PLAY</b>
    </div>
  );
}
