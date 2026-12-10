import rules

from apps.authz.rules import has_role_in_department, is_director_of, is_owner

# Lecture : bornée par le périmètre. Écriture : règles ci-dessous.
rules.add_perm("testapp.add_scopedthing", is_director_of)
rules.add_perm("testapp.change_scopedthing", is_director_of | is_owner)
rules.add_perm("testapp.delete_scopedthing", is_director_of)
rules.add_perm("testapp.view_scopedthing", has_role_in_department | is_owner)
