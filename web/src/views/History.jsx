import { useEffect, useState } from 'react';

// material-ui
import Grid from '@mui/material/Grid';
import Typography from '@mui/material/Typography';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Chip from '@mui/material/Chip';
import Alert from '@mui/material/Alert';

// project imports
import MainCard from 'ui-component/cards/MainCard';
import { api } from 'lib/api';

export default function History() {
  const [data, setData] = useState({ enabled: false, sessions: [], total: 0 });

  useEffect(() => {
    api.get('/api/history').then(setData);
  }, []);

  return (
    <Grid container spacing={3}>
      <Grid size={{ xs: 12 }}>
        <MainCard title="Histórico">
          {!data.enabled ? (
            <Alert severity="info">
              O histórico persistente (SQLite) não está habilitado nesta instalação. Ative <code>SQLITE_ENABLED</code> para manter o
              registro de execuções passadas.
            </Alert>
          ) : (
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Sessão</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Início</TableCell>
                  <TableCell>Fim</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {data.sessions.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={4}>
                      <Typography color="text.secondary">Nenhum registro ainda.</Typography>
                    </TableCell>
                  </TableRow>
                )}
                {data.sessions.map((s) => (
                  <TableRow key={s.session_id}>
                    <TableCell>{s.session_name}</TableCell>
                    <TableCell>
                      <Chip label={s.status} size="small" />
                    </TableCell>
                    <TableCell>{s.start_time}</TableCell>
                    <TableCell>{s.end_time}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </MainCard>
      </Grid>
    </Grid>
  );
}
