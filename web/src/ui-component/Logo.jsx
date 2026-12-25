// material-ui
import { useTheme } from '@mui/material/styles';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// assets
import { IconTerminal2 } from '@tabler/icons-react';

// ==============================|| LOGO ||============================== //

export default function Logo() {
  const theme = useTheme();

  return (
    <Stack direction="row" spacing={1} alignItems="center">
      <IconTerminal2 size={28} color={theme.vars.palette.primary.main} />
      <Typography variant="h3" sx={{ fontWeight: 700, color: theme.vars.palette.text.primary }}>
        desto
      </Typography>
    </Stack>
  );
}
