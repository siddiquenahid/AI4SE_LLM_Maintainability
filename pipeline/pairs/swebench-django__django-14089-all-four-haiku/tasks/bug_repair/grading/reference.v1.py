import copy
from collections.abc import Mapping


class OrderedSet:
    """
    A set which keeps the ordering of the inserted items.
    """

    def __init__(self, iterable=None):
        self.dict = dict.fromkeys(iterable or ())

    def add(self, item):
        self.dict[item] = None

    def remove(self, item):
        del self.dict[item]

    def discard(self, item):
        try:
            self.remove(item)
        except KeyError:
            pass

    def __iter__(self):
        return iter(self.dict)

    def __reversed__(self):
        return reversed(self.dict)

    def __contains__(self, item):
        if item in self.dict:
            return True
        else:
            return False

    def __bool__(self):
        if bool(self.dict):
            return True
        else:
            return False

    def __len__(self):
        return len(self.dict)


class MultiValueDictKeyError(KeyError):
    pass


class MultiValueDict(dict):
    """
    A subclass of dictionary customized to handle multiple values for the
    same key.

    >>> d = MultiValueDict({'name': ['Adrian', 'Simon'], 'position': ['Developer']})
    >>> d['name']
    'Simon'
    >>> d.getlist('name')
    ['Adrian', 'Simon']
    >>> d.getlist('doesnotexist')
    []
    >>> d.getlist('doesnotexist', ['Adrian', 'Simon'])
    ['Adrian', 'Simon']
    >>> d.get('lastname', 'nonexistent')
    'nonexistent'
    >>> d.setlist('lastname', ['Holovaty', 'Willison'])

    This class exists to solve the irritating problem raised by cgi.parse_qs,
    which returns a list for every key, even though most Web forms submit
    single name-value pairs.
    """
    def __init__(self, key_to_list_mapping=()):
        super().__init__(key_to_list_mapping)

    def __repr__(self):
        return "<%s: %s>" % (self.__class__.__name__, super().__repr__())

    def __getitem__(self, key):
        """
        Return the last data value for this key, or [] if it's an empty list;
        raise KeyError if not found.
        """
        try:
            lst = super().__getitem__(key)
        except KeyError:
            raise MultiValueDictKeyError(key)
        try:
            return lst[-1]
        except IndexError:
            return []

    def __setitem__(self, key, value):
        super().__setitem__(key, [value])

    def __copy__(self):
        return self.__class__([
            (x, y[:])
            for x, y in self.lists()
        ])

    def __deepcopy__(self, memo):
        res = self.__class__()
        memo[id(self)] = res
        for k, v in dict.items(self):
            dict.__setitem__(res, copy.deepcopy(k, memo),
                             copy.deepcopy(v, memo))
        return res

    def __getstate__(self):
        return {**self.__dict__, '_data': {x: self._getlist(x) for x in self}}

    def __setstate__(self, obj_dict):
        d = obj_dict.pop('_data', {})
        for n, val in d.items():
            self.setlist(n, val)
        self.__dict__.update(obj_dict)

    def get(self, key, default=None):
        """
        Return the last data value for the passed key. If key doesn't exist
        or value is an empty list, return `default`.
        """
        try:
            v = self[key]
        except KeyError:
            return default
        if v == []:
            return default
        else:
            return v

    def _getlist(self, key, default=None, force_list=False):
        """
        Return a list of values for the key.

        Used internally to manipulate values list. If force_list is True,
        return a new copy of values.
        """
        try:
            vals = super().__getitem__(key)
        except KeyError:
            if default is None:
                return []
            else:
                return default
        else:
            if force_list:
                if vals is not None:
                    vals = list(vals)
                else:
                    vals = None
            return vals

    def getlist(self, key, default=None):
        """
        Return the list of values for the key. If key doesn't exist, return a
        default value.
        """
        try:
            res = super().__getitem__(key)
        except KeyError:
            if default is None:
                return []
            else:
                return default
        else:
            if res is not None:
                res = list(res)
            else:
                res = None
            return res

    def setlist(self, key, list_):
        super().__setitem__(key, list_)

    def setdefault(self, key, default=None):
        if key not in self:
            self[key] = default
            # Do not return default here because __setitem__() may store
            # another value -- QueryDict.__setitem__() does. Look it up.
        return self[key]

    def setlistdefault(self, key, default_list=None):
        if key not in self:
            if default_list is None:
                default_list = []
            self.setlist(key, default_list)
            # Do not return default_list here because setlist() may store
            # another value -- QueryDict.setlist() does. Look it up.
        try:
            v = super().__getitem__(key)
        except KeyError:
            return []
        else:
            return v

    def appendlist(self, key, value):
        """Append an item to the internal list associated with key."""
        self.setlistdefault(key).append(value)

    def items(self):
        """
        Yield (key, value) pairs, where value is the last item in the list
        associated with the key.
        """
        for k in self:
            yield k, self[k]

    def lists(self):
        """Yield (key, list) pairs."""
        return iter(super().items())

    def values(self):
        """Yield the last value on every key list."""
        for k in self:
            yield self[k]

    def copy(self):
        """Return a shallow copy of this object."""
        return copy.copy(self)

    def update(self, *args, **kwargs):
        """Extend rather than replace existing key lists."""
        if len(args) > 1:
            raise TypeError("update expected at most 1 argument, got %d" % len(args))
        else:
            if args:
                x = args[0]
                if not isinstance(x, MultiValueDict):
                    if isinstance(x, Mapping):
                        x = x.items()
                    for k, v in x:
                        self.setlistdefault(k).append(v)
                else:
                    for k, lst in x.lists():
                        self.setlistdefault(k).extend(lst)
            for k, v in kwargs.items():
                self.setlistdefault(k).append(v)

    def dict(self):
        """Return current object as a dict with singular values."""
        return {k: self[k] for k in self}


class ImmutableList(tuple):
    """
    A tuple-like object that raises useful errors when it is asked to mutate.

    Example::

        >>> a = ImmutableList(range(5), warning="You cannot mutate this.")
        >>> a[3] = '4'
        Traceback (most recent call last):
            ...
        AttributeError: You cannot mutate this.
    """

    def __new__(cls, *args, warning='ImmutableList object is immutable.', **kwargs):
        obj = tuple.__new__(cls, *args, **kwargs)
        obj.warning = warning
        return obj

    def complain(self, *args, **kwargs):
        raise AttributeError(self.warning)

    # All list mutation functions complain.
    __delitem__ = complain
    __delslice__ = complain
    __iadd__ = complain
    __imul__ = complain
    __setitem__ = complain
    __setslice__ = complain
    append = complain
    extend = complain
    insert = complain
    pop = complain
    remove = complain
    sort = complain
    reverse = complain


class DictWrapper(dict):
    """
    Wrap accesses to a dictionary so that certain values (those starting with
    the specified prefix) are passed through a function before being returned.
    The prefix is removed before looking up the real value.

    Used by the SQL construction code to ensure that values are correctly
    quoted before being used.
    """
    def __init__(self, data, func, prefix):
        super().__init__(data)
        self.func = func
        self.prefix = prefix

    def __getitem__(self, key):
        """
        Retrieve the real value after stripping the prefix string (if
        present). If the prefix is present, pass the value through self.func
        before returning, otherwise return the raw value.
        """
        flag = key.startswith(self.prefix)
        if flag:
            key = key[len(self.prefix):]
        val = super().__getitem__(key)
        if flag:
            return self.func(val)
        else:
            return val


def _destruct_iterable_mapping_values(data):
    for n, e in enumerate(data):
        if len(e) != 2:
            raise ValueError(
                'dictionary update sequence element #{} has '
                'length {}; 2 is required.'.format(n, len(e))
            )
        else:
            if not isinstance(e[0], str):
                raise ValueError('Element key %r invalid, only strings are allowed' % e[0])
            else:
                yield tuple(e)


class CaseInsensitiveMapping(Mapping):
    """
    Mapping allowing case-insensitive key lookups. Original case of keys is
    preserved for iteration and string representation.

    Example::

        >>> ci_map = CaseInsensitiveMapping({'name': 'Jane'})
        >>> ci_map['Name']
        Jane
        >>> ci_map['NAME']
        Jane
        >>> ci_map['name']
        Jane
        >>> ci_map  # original case preserved
        {'name': 'Jane'}
    """

    def __init__(self, data):
        if not isinstance(data, Mapping):
            data = {x: y for x, y in _destruct_iterable_mapping_values(data)}
        self._store = {x.lower(): (x, y) for x, y in data.items()}

    def __getitem__(self, key):
        return self._store[key.lower()][1]

    def __len__(self):
        return len(self._store)

    def __eq__(self, other):
        return isinstance(other, Mapping) and {
            x.lower(): y for x, y in self.items()
        } == {
            x.lower(): y for x, y in other.items()
        }

    def __iter__(self):
        return (k for k, v in self._store.values())

    def __repr__(self):
        return repr({k: v for k, v in self._store.values()})

    def copy(self):
        return self
