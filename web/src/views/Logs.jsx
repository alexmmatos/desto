import { useEffect, useMemo, useRef, useState } from 'react';

// material-ui
import Grid from '@mui/material/Grid';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import MenuItem from '@mui/material/MenuItem';
import Box from '@mui/material/Box';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { wsUrl } from 'lib/api';

const LEVEL_COLORS = {
  ERROR: '#f44336',
  WARNING: '#ff9800',
  INFO: '#9e9e9e'
};

export default function Logs() {
  const [entries, setEntries] = useState([]);
  const [level, setLevel] = useState('ALL');
  const [search, setSearch] = useState('');
  const bottomRef = useRef(null);
  const ws = useRef(null);

  useEffect(() => {
    ws.current = new WebSocket(wsUrl('/ws/logs'));
    ws.current.onmessage = (event) => {
      const entry = JSON.parse(event.data);
      setEntries((prev) => [...prev.slice(-999), entry]);
    };
    return () => ws.current?.close();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: 'end' });
  }, [entries]);

  const filtered = useMemo(
    () =>
      entries.filter((e) => {
        if (level !== 'ALL' && e.level !== level) return false;
        if (search && !e.text.toLowerCase().includes(search.toLowerCase())) return false;
        return true;
      }),
    [entries, level, search]
  );

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12 }}>
        <MainCard
          title="Logs"
          secondary={
            <Button size="small" onClick={() => setEntries([])}>
              Limpar
            </Button>
          }
        >
          <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
            <TextField select size="small" label="Nível" value={level} onChange={(e) => setLevel(e.target.value)} sx={{ width: 140 }}>
              <MenuItem value="ALL">Todos</MenuItem>
              <MenuItem value="INFO">INFO</MenuItem>
              <MenuItem value="WARNING">WARNING</MenuItem>
              <MenuItem value="ERROR">ERROR</MenuItem>
            </TextField>
            <TextField size="small" label="Buscar" value={search} onChange={(e) => setSearch(e.target.value)} fullWidth />
          </Stack>
          <Box
            sx={{
              fontFamily: 'monospace',
              fontSize: 13,
              bgcolor: 'background.default',
              borderRadius: 1,
              p: 2,
              height: 480,
              overflowY: 'auto'
            }}
          >
            {filtered.length === 0 && <Typography color="text.secondary">Sem logs ainda.</Typography>}
            {filtered.map((e, idx) => (
              <Box key={idx} sx={{ color: LEVEL_COLORS[e.level] || 'text.primary', whiteSpace: 'pre-wrap' }}>
                [{e.time}] {e.text}
              </Box>
            ))}
            <div ref={bottomRef} />
          </Box>
        </MainCard>
      </Grid>
    </Grid>
  );
}
