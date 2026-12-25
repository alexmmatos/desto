import { useEffect, useRef, useState } from 'react';

// material-ui
import Grid from '@mui/material/Grid';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import LinearProgress from '@mui/material/LinearProgress';
import Stack from '@mui/material/Stack';
import Box from '@mui/material/Box';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';

// third party
import Chart from 'react-apexcharts';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { wsUrl } from 'lib/api';

const MAX_POINTS = 30;

function StatCard({ title, value, color }) {
  return (
    <MainCard>
      <Typography variant="subtitle2" color="text.secondary">
        {title}
      </Typography>
      <Typography variant="h2" sx={{ color: color || 'text.primary', mt: 0.5 }}>
        {value}
      </Typography>
    </MainCard>
  );
}

export default function Dashboard() {
  const [snapshot, setSnapshot] = useState({ rows: [], counts: { total: 0, running: 0, finished: 0, failed: 0 } });
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);
  const sessionsWs = useRef(null);
  const statsWs = useRef(null);

  useEffect(() => {
    sessionsWs.current = new WebSocket(wsUrl('/ws/sessions'));
    sessionsWs.current.onmessage = (event) => setSnapshot(JSON.parse(event.data));

    statsWs.current = new WebSocket(wsUrl('/ws/stats'));
    statsWs.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setStats(data);
      setHistory((prev) => [...prev.slice(-(MAX_POINTS - 1)), { time: Date.now(), cpu: data.cpu_percent, mem: data.memory_percent }]);
    };

    return () => {
      sessionsWs.current?.close();
      statsWs.current?.close();
    };
  }, []);

  const chartOptions = {
    chart: { toolbar: { show: false }, animations: { enabled: false } },
    xaxis: { labels: { show: false }, axisTicks: { show: false } },
    yaxis: { min: 0, max: 100, labels: { formatter: (v) => `${v}%` } },
    stroke: { curve: 'smooth', width: 2 },
    colors: ['#2196f3', '#ff9800'],
    legend: { position: 'top' },
    tooltip: { y: { formatter: (v) => `${v.toFixed(1)}%` } },
    dataLabels: { enabled: false }
  };

  const chartSeries = [
    { name: 'CPU', data: history.map((h) => h.cpu) },
    { name: 'Memória', data: history.map((h) => h.mem) }
  ];

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard title="Total" value={snapshot.counts.total} />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard title="Em execução" value={snapshot.counts.running} color="success.main" />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard title="Finalizados" value={snapshot.counts.finished} />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard title="Com erro" value={snapshot.counts.failed} color="error.main" />
      </Grid>

      <Grid size={{ xs: 12, md: 8 }}>
        <MainCard title="Uso do sistema (tempo real)">
          <Chart options={chartOptions} series={chartSeries} type="line" height={260} />
        </MainCard>
      </Grid>

      <Grid size={{ xs: 12, md: 4 }}>
        <MainCard title="Recursos">
          {stats ? (
            <Stack spacing={2}>
              <Box>
                <Stack direction="row" justifyContent="space-between">
                  <Typography variant="body2">CPU</Typography>
                  <Typography variant="body2">{stats.cpu_percent.toFixed(1)}%</Typography>
                </Stack>
                <LinearProgress variant="determinate" value={stats.cpu_percent} sx={{ height: 8, borderRadius: 4 }} />
              </Box>
              <Box>
                <Stack direction="row" justifyContent="space-between">
                  <Typography variant="body2">Memória</Typography>
                  <Typography variant="body2">
                    {stats.memory_percent.toFixed(1)}% ({stats.memory_used_gb} GB)
                  </Typography>
                </Stack>
                <LinearProgress variant="determinate" value={stats.memory_percent} color="warning" sx={{ height: 8, borderRadius: 4 }} />
              </Box>
              <Box>
                <Stack direction="row" justifyContent="space-between">
                  <Typography variant="body2">Disco</Typography>
                  <Typography variant="body2">
                    {stats.disk_percent.toFixed(1)}% ({stats.disk_used_gb} GB)
                  </Typography>
                </Stack>
                <LinearProgress variant="determinate" value={stats.disk_percent} color="secondary" sx={{ height: 8, borderRadius: 4 }} />
              </Box>
              <Typography variant="caption" color="text.secondary">
                tmux server: {stats.tmux_cpu} CPU · {stats.tmux_mem} RAM
              </Typography>
            </Stack>
          ) : (
            <Typography color="text.secondary">Conectando…</Typography>
          )}
        </MainCard>
      </Grid>

      <Grid size={{ xs: 12 }}>
        <MainCard title="Sessões recentes">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Nome</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Comando</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {snapshot.rows.length === 0 && (
                <TableRow>
                  <TableCell colSpan={3}>
                    <Typography color="text.secondary">Nenhuma sessão ainda.</Typography>
                  </TableCell>
                </TableRow>
              )}
              {snapshot.rows.map((row) => (
                <TableRow key={row.name}>
                  <TableCell>{row.name}</TableCell>
                  <TableCell>
                    <Chip label={row.label} size="small" sx={{ bgcolor: row.color, color: '#fff' }} />
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: 420 }}>
                      {row.command}
                    </Typography>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </MainCard>
      </Grid>
    </Grid>
  );
}
