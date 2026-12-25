import { useEffect, useRef, useState } from 'react';

// material-ui
import Grid from '@mui/material/Grid';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import IconButton from '@mui/material/IconButton';
import Chip from '@mui/material/Chip';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import TextField from '@mui/material/TextField';
import MenuItem from '@mui/material/MenuItem';
import Alert from '@mui/material/Alert';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';

// assets
import { IconPlus, IconTrash } from '@tabler/icons-react';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { api, wsUrl } from 'lib/api';

const WEEKDAY_LABELS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];

function describeWeekdays(weekdaysStr) {
  const days = (weekdaysStr || '')
    .split(',')
    .filter((d) => d !== '')
    .map(Number);
  if (days.length === 5 && [0, 1, 2, 3, 4].every((d) => days.includes(d))) return 'Seg a Sex';
  if (days.length === 7) return 'Todos os dias';
  return days
    .sort((a, b) => a - b)
    .map((d) => WEEKDAY_LABELS[d])
    .join(', ');
}

function NewScheduleDialog({ open, onClose, scripts, onCreated }) {
  const [name, setName] = useState('');
  const [sessionName, setSessionName] = useState('');
  const [scriptFilename, setScriptFilename] = useState('');
  const [args, setArgs] = useState('.');
  const [weekdays, setWeekdays] = useState([0, 1, 2, 3, 4]);
  const [startTime, setStartTime] = useState('08:00');
  const [endTime, setEndTime] = useState('17:00');
  const [intervalMinutes, setIntervalMinutes] = useState(30);
  const [error, setError] = useState('');

  const submit = async () => {
    try {
      await api.post('/api/windowed_schedules', {
        name,
        session_name: sessionName,
        script_paths: [scriptFilename],
        arguments: args,
        weekdays,
        start_time: startTime,
        end_time: endTime,
        interval_minutes: Number(intervalMinutes)
      });
      setName('');
      setSessionName('');
      setScriptFilename('');
      setError('');
      onCreated();
      onClose();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>Novo agendamento</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} autoFocus fullWidth />
          <TextField
            select
            label="Script"
            value={scriptFilename}
            onChange={(e) => {
              setScriptFilename(e.target.value);
              if (!sessionName) setSessionName(e.target.value.replace(/\.[^.]+$/, ''));
            }}
            fullWidth
          >
            {scripts.map((s) => (
              <MenuItem key={s.filename} value={s.filename}>
                {s.icon} {s.filename}
              </MenuItem>
            ))}
          </TextField>
          <TextField label="Nome da sessão" value={sessionName} onChange={(e) => setSessionName(e.target.value)} fullWidth />
          <TextField label="Argumentos" value={args} onChange={(e) => setArgs(e.target.value)} fullWidth />

          <div>
            <Typography variant="caption" color="text.secondary">
              Dias da semana
            </Typography>
            <ToggleButtonGroup
              value={weekdays}
              onChange={(e, value) => setWeekdays(value)}
              size="small"
              sx={{ display: 'flex', flexWrap: 'wrap', mt: 0.5 }}
            >
              {WEEKDAY_LABELS.map((label, idx) => (
                <ToggleButton key={idx} value={idx}>
                  {label}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
          </div>

          <Stack direction="row" spacing={2}>
            <TextField
              label="Início"
              type="time"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              fullWidth
              slotProps={{ inputLabel: { shrink: true } }}
            />
            <TextField
              label="Fim"
              type="time"
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              fullWidth
              slotProps={{ inputLabel: { shrink: true } }}
            />
          </Stack>
          <TextField
            label="Repetir a cada (minutos)"
            type="number"
            value={intervalMinutes}
            onChange={(e) => setIntervalMinutes(e.target.value)}
            slotProps={{ htmlInput: { min: 1 } }}
            fullWidth
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button
          variant="contained"
          onClick={submit}
          disabled={!name.trim() || !sessionName.trim() || !scriptFilename || weekdays.length === 0}
        >
          Criar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default function Schedules() {
  const [schedules, setSchedules] = useState([]);
  const [scripts, setScripts] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [newOpen, setNewOpen] = useState(false);
  const ws = useRef(null);
  const pollRef = useRef(null);

  const loadSchedules = () => api.get('/api/windowed_schedules').then(setSchedules);

  useEffect(() => {
    loadSchedules();
    api.get('/api/scripts').then(setScripts);

    ws.current = new WebSocket(wsUrl('/ws/sessions'));
    ws.current.onmessage = (event) => setSessions(JSON.parse(event.data).rows);

    // Schedules change rarely; a slow poll is enough to reflect what the background checker does.
    pollRef.current = setInterval(loadSchedules, 10000);

    return () => {
      ws.current?.close();
      clearInterval(pollRef.current);
    };
  }, []);

  const isRunning = (sessionName) => sessions.some((r) => r.name === sessionName && r.tmux_active);

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12 }}>
        <MainCard
          title="Agendamentos"
          secondary={
            <Button startIcon={<IconPlus size={18} />} onClick={() => setNewOpen(true)}>
              Novo
            </Button>
          }
        >
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            Roda o script em segundo plano, repetindo em intervalos, apenas dentro da janela de horário e dias escolhidos. Fora da janela,
            uma execução em andamento é encerrada automaticamente.
          </Typography>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Nome</TableCell>
                <TableCell>Dias</TableCell>
                <TableCell>Janela</TableCell>
                <TableCell>Intervalo</TableCell>
                <TableCell>Status</TableCell>
                <TableCell align="right">Ações</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {schedules.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6}>
                    <Typography color="text.secondary">Nenhum agendamento ainda.</Typography>
                  </TableCell>
                </TableRow>
              )}
              {schedules.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>{s.name}</TableCell>
                  <TableCell>{describeWeekdays(s.weekdays)}</TableCell>
                  <TableCell>
                    {s.start_time} - {s.end_time}
                  </TableCell>
                  <TableCell>a cada {s.interval_minutes} min</TableCell>
                  <TableCell>
                    {isRunning(s.current_session_name) ? (
                      <Chip label={`rodando: ${s.current_session_name}`} size="small" color="success" />
                    ) : (
                      <Chip label="parado" size="small" variant="outlined" />
                    )}
                  </TableCell>
                  <TableCell align="right">
                    <IconButton size="small" onClick={() => api.delete(`/api/windowed_schedules/${s.id}`).then(loadSchedules)}>
                      <IconTrash size={16} />
                    </IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </MainCard>
      </Grid>

      <NewScheduleDialog open={newOpen} onClose={() => setNewOpen(false)} scripts={scripts} onCreated={loadSchedules} />
    </Grid>
  );
}
