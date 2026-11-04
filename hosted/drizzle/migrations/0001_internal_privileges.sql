-- Forward-only correction. Internal audit writes are not a browser RPC.
revoke execute on function public.dt_audit(uuid,text,jsonb) from public,anon,authenticated,service_role;
revoke execute on function public.handle_new_user() from public,anon,authenticated,service_role;
-- Storage and the database agree on exactly one MiB. Keep bucket private.
update storage.buckets set file_size_limit=1048576, public=false where id='sources';
