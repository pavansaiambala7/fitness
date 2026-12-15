import DirectionsRunIcon from '@mui/icons-material/DirectionsRun';
import DirectionsBikeIcon from '@mui/icons-material/DirectionsBike';
import PoolIcon from '@mui/icons-material/Pool';
import FitnessCenterIcon from '@mui/icons-material/FitnessCenter';
import SelfImprovementIcon from '@mui/icons-material/SelfImprovement';
import HikingIcon from '@mui/icons-material/Hiking';
import DirectionsWalkIcon from '@mui/icons-material/DirectionsWalk';
import SportsGymnasticsIcon from '@mui/icons-material/SportsGymnastics';

export const ACTIVITY_TYPES = [
  'RUNNING',
  'CYCLING',
  'SWIMMING',
  'WEIGHT_TRAINING',
  'YOGA',
  'HIKING',
  'WALKING',
  'OTHER',
];

const ICONS = {
  RUNNING: DirectionsRunIcon,
  CYCLING: DirectionsBikeIcon,
  SWIMMING: PoolIcon,
  WEIGHT_TRAINING: FitnessCenterIcon,
  YOGA: SelfImprovementIcon,
  HIKING: HikingIcon,
  WALKING: DirectionsWalkIcon,
  OTHER: SportsGymnasticsIcon,
};

export function ActivityIcon({ type, ...props }) {
  const Icon = ICONS[type] || SportsGymnasticsIcon;
  return <Icon {...props} />;
}

export const formatActivityType = (type) =>
  (type || 'Unknown')
    .toLowerCase()
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');

export const formatDateTime = (iso) =>
  new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

export const formatNumber = (n) => Number(n || 0).toLocaleString();
