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

// assets
import { IconPlayerPlay, IconTrash, IconPlus, IconStar, IconPlayerStop, IconRefresh } from '@tabler/icons-react';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { api, wsUrl } from 'lib/api';

function NewScriptDialog({ open, onClose, onCreated }) {
  const [name, setName] = useState('');
  const [kind, setKind] = useState('bash');
  const [code, setCode] = useState('');
  const [error, setError] = useState('');

  const submit = async () => {
    try {
      await api.post('/api/scripts', { name, code, kind });
      setName('');
      setCode('');
      setError('');
      onCreated();
      onClose();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Novo script</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} autoFocus fullWidth />
          <TextField select label="Tipo" value={kind} onChange={(e) => setKind(e.target.value)} fullWidth>
            <MenuItem value="bash">bash</MenuItem>
            <MenuItem value="python">python</MenuItem>
          </TextField>
          <TextField
            label="Código"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            multiline
            minRows={8}
            fullWidth
            slotProps={{ input: { sx: { fontFamily: 'monospace', fontSize: 13 } } }}
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button variant="contained" onClick={submit} disabled={!name.trim()}>
          Criar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function RunScriptDialog({ open, onClose, filename, onRun }) {
  const [sessionName, setSessionName] = useState('');
  const [args, setArgs] = useState('.');
  const [error, setError] = useState('');

  useEffect(() => {
    if (open) {
      setSessionName(filename ? filename.replace(/\.[^.]+$/, '') + '_' + Date.now().toString().slice(-5) : '');
      setError('');
    }
  }, [open, filename]);

  const submit = async () => {
    try {
      await api.post(`/api/scripts/${encodeURIComponent(filename)}/run`, { session_name: sessionName, arguments: args });
      onRun();
      onClose();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>Executar {filename}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField label="Nome da sessão" value={sessionName} onChange={(e) => setSessionName(e.target.value)} fullWidth />
          <TextField label="Argumentos" value={args} onChange={(e) => setArgs(e.target.value)} fullWidth />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button variant="contained" onClick={submit} disabled={!sessionName.trim()}>
          Executar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

export default function Scripts() {
  const [scripts, setScripts] = useState([]);
  const [chain, setChain] = useState([]);
  const [favorites, setFavorites] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [newOpen, setNewOpen] = useState(false);
  const [runTarget, setRunTarget] = useState(null);
  const [newFavName, setNewFavName] = useState('');
  const [newFavCommand, setNewFavCommand] = useState('');
  const [scriptsDir, setScriptsDir] = useState('');
  const sessionsWs = useRef(null);
  const scriptsWs = useRef(null);

  const loadScripts = () => api.get('/api/scripts').then(setScripts);
  const loadChain = () => api.get('/api/chain').then(setChain);
  const loadFavorites = () => api.get('/api/favorites').then(setFavorites);

  useEffect(() => {
    loadScripts();
    loadChain();
    loadFavorites();
    api.get('/api/settings').then((s) => setScriptsDir(s.scripts_dir));

    sessionsWs.current = new WebSocket(wsUrl('/ws/sessions'));
    sessionsWs.current.onmessage = (event) => setSessions(JSON.parse(event.data).rows);

    // Picks up scripts added, renamed or removed directly in the scripts folder, not just
    // through this page, so the list stays live without a manual refresh.
    scriptsWs.current = new WebSocket(wsUrl('/ws/scripts'));
    scriptsWs.current.onmessage = (event) => setScripts(JSON.parse(event.data));

    return () => {
      sessionsWs.current?.close();
      scriptsWs.current?.close();
    };
  }, []);

  const addToChain = async (filename) => {
    await api.post('/api/chain', { script_path: `${scriptsDir}/${filename}`, arguments: '.' });
    loadChain();
  };

  const runChain = async () => {
    const sessionName = `chain_${Date.now().toString().slice(-6)}`;
    await api.post('/api/chain/run', { session_name: sessionName });
    loadChain();
  };

  const addFavorite = async () => {
    if (!newFavName.trim() || !newFavCommand.trim()) return;
    await api.post('/api/favorites', { name: newFavName, command: newFavCommand });
    setNewFavName('');
    setNewFavCommand('');
    loadFavorites();
  };

  const runFavorite = async (fav) => {
    await api.post('/api/favorites/run', { favorite_id: fav.favorite_id ?? fav.id, name: fav.name, command: fav.command });
  };

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12, md: 7 }}>
        <MainCard
          title="Scripts disponíveis"
          secondary={
            <Button startIcon={<IconPlus size={18} />} onClick={() => setNewOpen(true)}>
              Novo
            </Button>
          }
        >
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Nome</TableCell>
                <TableCell>Tipo</TableCell>
                <TableCell align="right">Ações</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {scripts.length === 0 && (
                <TableRow>
                  <TableCell colSpan={3}>
                    <Typography color="text.secondary">Nenhum script ainda.</Typography>
                  </TableCell>
                </TableRow>
              )}
              {scripts.map((s) => (
                <TableRow key={s.filename}>
                  <TableCell>{s.filename}</TableCell>
                  <TableCell>
                    <Chip label={`${s.icon} ${s.type}`} size="small" variant="outlined" />
                  </TableCell>
                  <TableCell align="right">
                    <IconButton size="small" color="success" onClick={() => setRunTarget(s.filename)}>
                      <IconPlayerPlay size={18} />
                    </IconButton>
                    <IconButton size="small" onClick={() => addToChain(s.filename)}>
                      <IconPlus size={18} />
                    </IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </MainCard>
      </Grid>

      <Grid size={{ xs: 12, md: 5 }}>
        <Stack spacing={3}>
          <MainCard
            title="Fila de execução"
            secondary={
              chain.length > 0 && (
                <Button size="small" onClick={() => api.delete('/api/chain').then(loadChain)}>
                  Limpar
                </Button>
              )
            }
          >
            {chain.length === 0 ? (
              <Typography color="text.secondary">Fila vazia. Adicione scripts com o ícone +.</Typography>
            ) : (
              <>
                <Stack spacing={1}>
                  {chain.map((c, idx) => (
                    <Typography key={idx} variant="body2">
                      {idx + 1}. {c.script_path}
                    </Typography>
                  ))}
                </Stack>
                <Button sx={{ mt: 2 }} variant="contained" size="small" onClick={runChain}>
                  Executar fila
                </Button>
              </>
            )}
          </MainCard>

          <MainCard title="Favoritos">
            <Stack spacing={1} sx={{ mb: 2 }}>
              {favorites.length === 0 && <Typography color="text.secondary">Nenhum favorito.</Typography>}
              {favorites.map((f) => (
                <Stack key={f.favorite_id ?? f.id} direction="row" alignItems="center" justifyContent="space-between">
                  <Stack>
                    <Typography variant="body2">{f.name}</Typography>
                    <Typography variant="caption" color="text.secondary">
                      {f.command}
                    </Typography>
                  </Stack>
                  <Stack direction="row">
                    <IconButton size="small" color="success" onClick={() => runFavorite(f)}>
                      <IconPlayerPlay size={16} />
                    </IconButton>
                    <IconButton size="small" onClick={() => api.delete(`/api/favorites/${f.favorite_id ?? f.id}`).then(loadFavorites)}>
                      <IconTrash size={16} />
                    </IconButton>
                  </Stack>
                </Stack>
              ))}
            </Stack>
            <Stack direction="row" spacing={1}>
              <TextField size="small" label="Nome" value={newFavName} onChange={(e) => setNewFavName(e.target.value)} />
              <TextField size="small" label="Comando" value={newFavCommand} onChange={(e) => setNewFavCommand(e.target.value)} fullWidth />
              <IconButton color="primary" onClick={addFavorite}>
                <IconStar size={18} />
              </IconButton>
            </Stack>
          </MainCard>
        </Stack>
      </Grid>

      <Grid size={{ xs: 12 }}>
        <MainCard
          title="Processos"
          secondary={
            <Button color="error" size="small" onClick={() => api.post('/api/sessions/kill_all')}>
              Encerrar Tudo
            </Button>
          }
        >
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Nome</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Comando</TableCell>
                <TableCell align="right">Ações</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {sessions.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4}>
                    <Typography color="text.secondary">Nenhuma sessão.</Typography>
                  </TableCell>
                </TableRow>
              )}
              {sessions.map((row) => (
                <TableRow key={row.name}>
                  <TableCell>{row.name}</TableCell>
                  <TableCell>
                    <Chip label={row.label} size="small" sx={{ bgcolor: row.color, color: '#fff' }} />
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: 320 }}>
                      {row.command}
                    </Typography>
                  </TableCell>
                  <TableCell align="right">
                    {row.tmux_active && (
                      <IconButton size="small" color="warning" onClick={() => api.post(`/api/sessions/${row.name}/stop`)}>
                        <IconPlayerStop size={16} />
                      </IconButton>
                    )}
                    <IconButton size="small" onClick={() => api.post(`/api/sessions/${row.name}/rerun`, { command: row.command })}>
                      <IconRefresh size={16} />
                    </IconButton>
                    <IconButton size="small" onClick={() => api.delete(`/api/sessions/${row.name}`)}>
                      <IconTrash size={16} />
                    </IconButton>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </MainCard>
      </Grid>

      <NewScriptDialog open={newOpen} onClose={() => setNewOpen(false)} onCreated={loadScripts} />
      <RunScriptDialog open={!!runTarget} onClose={() => setRunTarget(null)} filename={runTarget} onRun={loadScripts} />
    </Grid>
  );
}
