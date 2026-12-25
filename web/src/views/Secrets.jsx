import { useEffect, useState } from 'react';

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
import TextField from '@mui/material/TextField';
import MenuItem from '@mui/material/MenuItem';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import Alert from '@mui/material/Alert';
import Chip from '@mui/material/Chip';

// assets
import { IconEye, IconEyeOff, IconTrash, IconPlus } from '@tabler/icons-react';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { api } from 'lib/api';

const GLOBAL_SCOPE = '__global__';

function NewSecretDialog({ open, onClose, scriptOptions, onCreated }) {
  const [name, setName] = useState('');
  const [value, setValue] = useState('');
  const [scope, setScope] = useState(GLOBAL_SCOPE);
  const [error, setError] = useState('');

  const submit = async () => {
    try {
      await api.post('/api/secrets', { name, value, scope });
      setName('');
      setValue('');
      setScope(GLOBAL_SCOPE);
      setError('');
      onCreated();
      onClose();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>Nova secret</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {error && <Alert severity="error">{error}</Alert>}
          <TextField label="Nome" value={name} onChange={(e) => setName(e.target.value)} autoFocus fullWidth />
          <TextField label="Valor" value={value} onChange={(e) => setValue(e.target.value)} type="password" fullWidth />
          <TextField select label="Escopo" value={scope} onChange={(e) => setScope(e.target.value)} fullWidth>
            <MenuItem value={GLOBAL_SCOPE}>Global</MenuItem>
            {scriptOptions.map((f) => (
              <MenuItem key={f} value={f}>
                {f}
              </MenuItem>
            ))}
          </TextField>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancelar</Button>
        <Button variant="contained" onClick={submit} disabled={!name.trim() || !value.trim()}>
          Salvar
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function SecretRow({ secret, onDeleted }) {
  const [revealed, setRevealed] = useState(null);

  const toggleReveal = async () => {
    if (revealed !== null) {
      setRevealed(null);
      return;
    }
    const data = await api.get(`/api/secrets/${secret.id}/reveal`);
    setRevealed(data.value);
  };

  return (
    <TableRow>
      <TableCell>{secret.name}</TableCell>
      <TableCell>
        <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>
          {revealed !== null ? revealed : '••••••••'}
        </Typography>
      </TableCell>
      <TableCell align="right">
        <IconButton size="small" onClick={toggleReveal}>
          {revealed !== null ? <IconEyeOff size={16} /> : <IconEye size={16} />}
        </IconButton>
        <IconButton size="small" onClick={() => api.delete(`/api/secrets/${secret.id}`).then(onDeleted)}>
          <IconTrash size={16} />
        </IconButton>
      </TableCell>
    </TableRow>
  );
}

export default function Secrets() {
  const [secretsByScope, setSecretsByScope] = useState({});
  const [scriptOptions, setScriptOptions] = useState([]);
  const [newOpen, setNewOpen] = useState(false);

  const load = () => api.get('/api/secrets').then(setSecretsByScope);

  useEffect(() => {
    load();
    api.get('/api/secrets/scripts').then(setScriptOptions);
  }, []);

  const scopes = Object.keys(secretsByScope);

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12 }}>
        <MainCard
          title="Secrets"
          secondary={
            <Button startIcon={<IconPlus size={18} />} onClick={() => setNewOpen(true)}>
              Nova secret
            </Button>
          }
        >
          {scopes.length === 0 && <Typography color="text.secondary">Nenhuma secret cadastrada.</Typography>}
          <Stack spacing={3}>
            {scopes.map((scope) => (
              <div key={scope}>
                <Chip
                  label={scope === GLOBAL_SCOPE ? 'Global' : scope}
                  size="small"
                  color={scope === GLOBAL_SCOPE ? 'primary' : 'default'}
                  sx={{ mb: 1 }}
                />
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Nome</TableCell>
                      <TableCell>Valor</TableCell>
                      <TableCell align="right">Ações</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {secretsByScope[scope].map((secret) => (
                      <SecretRow key={secret.id} secret={secret} onDeleted={load} />
                    ))}
                  </TableBody>
                </Table>
              </div>
            ))}
          </Stack>
        </MainCard>
      </Grid>

      <NewSecretDialog open={newOpen} onClose={() => setNewOpen(false)} scriptOptions={scriptOptions} onCreated={load} />
    </Grid>
  );
}
