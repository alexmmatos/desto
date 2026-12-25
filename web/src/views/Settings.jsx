import { useEffect, useState } from 'react';

// material-ui
import Grid from '@mui/material/Grid';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Chip from '@mui/material/Chip';
import Alert from '@mui/material/Alert';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import CircularProgress from '@mui/material/CircularProgress';

// assets
import { IconPlus } from '@tabler/icons-react';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { api } from 'lib/api';

function PackagesCard() {
  const [pkgs, setPkgs] = useState(null);
  const [name, setName] = useState('');
  const [installing, setInstalling] = useState(false);
  const [message, setMessage] = useState(null);

  const load = () => api.get('/api/packages').then(setPkgs);

  useEffect(() => {
    load();
  }, []);

  const install = async () => {
    setInstalling(true);
    setMessage(null);
    try {
      await api.post('/api/packages', { name: name.trim() });
      setMessage({ severity: 'success', text: `${name.trim()} instalado.` });
      setName('');
      load();
    } catch (e) {
      setMessage({ severity: 'error', text: e.message });
    } finally {
      setInstalling(false);
    }
  };

  return (
    <MainCard title="Bibliotecas Python">
      <Stack spacing={2}>
        {message && <Alert severity={message.severity}>{message.text}</Alert>}
        <Stack direction="row" spacing={1}>
          <TextField
            label="Pacote (ex: requests ou requests==2.31.0)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && name.trim() && !installing && install()}
            fullWidth
            size="small"
          />
          <Button
            variant="contained"
            startIcon={installing ? <CircularProgress size={16} color="inherit" /> : <IconPlus size={18} />}
            onClick={install}
            disabled={!name.trim() || installing}
          >
            Instalar
          </Button>
        </Stack>
        {pkgs === null ? (
          <Typography color="text.secondary">Carregando...</Typography>
        ) : (
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Nome</TableCell>
                <TableCell>Versão</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {pkgs.map((p) => (
                <TableRow key={p.name}>
                  <TableCell>{p.name}</TableCell>
                  <TableCell>{p.version}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Stack>
    </MainCard>
  );
}

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [pythonExecutable, setPythonExecutable] = useState('');
  const [pushbulletKey, setPushbulletKey] = useState('');
  const [message, setMessage] = useState(null);

  const load = () =>
    api.get('/api/settings').then((data) => {
      setSettings(data);
      setPythonExecutable(data.python_executable);
      setPushbulletKey(data.pushbullet_api_key);
    });

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    try {
      await api.put('/api/settings', { python_executable: pythonExecutable, pushbullet_api_key: pushbulletKey });
      setMessage({ severity: 'success', text: 'Configurações salvas.' });
      load();
    } catch (e) {
      setMessage({ severity: 'error', text: e.message });
    }
  };

  const testNotification = async () => {
    try {
      await api.post('/api/settings/test_notification');
      setMessage({ severity: 'success', text: 'Notificação de teste enviada.' });
    } catch (e) {
      setMessage({ severity: 'error', text: e.message });
    }
  };

  if (!settings) return null;

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12, md: 7 }}>
        <MainCard title="Configurações">
          <Stack spacing={2}>
            {message && <Alert severity={message.severity}>{message.text}</Alert>}
            <TextField label="Executável Python" value={pythonExecutable} onChange={(e) => setPythonExecutable(e.target.value)} fullWidth />
            <TextField
              label="Pushbullet API Key"
              value={pushbulletKey}
              onChange={(e) => setPushbulletKey(e.target.value)}
              type="password"
              fullWidth
            />
            <Stack direction="row" spacing={1}>
              <Button variant="contained" onClick={save}>
                Salvar
              </Button>
              <Button onClick={testNotification} disabled={!pushbulletKey}>
                Testar notificação
              </Button>
            </Stack>
          </Stack>
        </MainCard>
      </Grid>

      <Grid size={{ xs: 12, md: 5 }}>
        <MainCard title="Sobre">
          <Stack spacing={1.5}>
            <Stack direction="row" justifyContent="space-between">
              <Typography variant="body2">Versão</Typography>
              <Typography variant="body2">{settings.version}</Typography>
            </Stack>
            <Stack direction="row" justifyContent="space-between">
              <Typography variant="body2">Redis</Typography>
              <Chip
                label={settings.redis_connected ? 'conectado' : 'desconectado'}
                color={settings.redis_connected ? 'success' : 'error'}
                size="small"
              />
            </Stack>
            <Stack direction="row" justifyContent="space-between">
              <Typography variant="body2">SQLite (histórico)</Typography>
              <Chip
                label={settings.sqlite_enabled ? 'habilitado' : 'desabilitado'}
                color={settings.sqlite_enabled ? 'success' : 'default'}
                size="small"
              />
            </Stack>
            <Stack>
              <Typography variant="body2">Scripts</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: 'monospace', wordBreak: 'break-all' }}>
                {settings.scripts_dir}
              </Typography>
            </Stack>
            <Stack>
              <Typography variant="body2">Logs</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: 'monospace', wordBreak: 'break-all' }}>
                {settings.logs_dir}
              </Typography>
            </Stack>
          </Stack>
        </MainCard>
      </Grid>

      <Grid size={{ xs: 12 }}>
        <PackagesCard />
      </Grid>
    </Grid>
  );
}
