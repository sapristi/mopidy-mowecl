import { useState, useMemo } from "react";
import { connect } from "react-redux";

import TextField from "@mui/material/TextField";
import FormControl from "@mui/material/FormControl";
import Select from "@mui/material/Select";

import { getSearchUris } from "@/utils";
import { runSearch } from "@/components/panels/search/runSearch";
import { useMopidyURL } from "@/hooks";

export const SearchInput = connect((state) => ({
  mopidyCli: state.mopidy.client,
  uri_schemes: state.settings.uri_schemes,
  search_history_length:
    state.settings.persistant.generic.search_history_length,
}))(({
  mopidyCli,
  uri_schemes,
  dispatch,
  closePopover,
  search_history_length,
}) => {
  const baseURL = useMopidyURL();
  const searchUris = useMemo(() => getSearchUris(uri_schemes), [uri_schemes]);
  const initialSelecterUri = localStorage.getItem("searchSelectedURI") || "all";

  const [selectedUri, setSelectedUri] = useState(initialSelecterUri);
  const [input, setInput] = useState(() => "");

  const triggerSearch = (key) => {
    if (key !== "Enter") return;
    if (input.length === 0) return;

    runSearch({
      mopidyCli,
      baseURL,
      dispatch,
      query: input,
      scope: selectedUri,
      searchHistoryLength: search_history_length,
      recordHistory: true,
    });
    closePopover();
  };

  return (
    <div>
      <TextField
        variant="outlined"
        value={input}
        onChange={(event) => setInput(event.target.value)}
        onKeyPress={(event) => triggerSearch(event.key)}
        autoFocus={true}
      />
      <FormControl variant="outlined">
        <Select
          native
          value={selectedUri}
          onChange={(event) => {
            localStorage.setItem("searchSelectedURI", event.target.value);
            setSelectedUri(event.target.value);
          }}
          onKeyPress={(event) => triggerSearch(event.key)}
        >
          <option value={"all"}>All</option>
          {searchUris.map(([uri, uriHuman]) => (
            <option value={uri} key={uri}>
              {uriHuman}
            </option>
          ))}
        </Select>
      </FormControl>
    </div>
  );
});
